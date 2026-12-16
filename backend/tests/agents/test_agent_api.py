"""The agent behind the real HTTP endpoints: upload, live progress, review, retake (AG-02/03)."""

from __future__ import annotations

import asyncio
import io
import json
from typing import Any
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from PIL import Image

from phero.config import Settings
from phero.container import Container
from phero.presentation.main import create_app
from tests.agents.world import BLURRED, GOOD, World, over_cap
from tests.fakes.auth import FakeAuthRepository, FakePasswordHasher
from tests.fakes.dropoff_queries import FakeDropoffQueryRepository
from tests.fakes.ml import FakeQualityGate
from tests.fakes.network import FakeCollectorRepository, FakeCompanyRepository
from tests.fakes.payout import FakePayoutProvider
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage


def _client(world: World) -> AsyncClient:
    collectors = FakeCollectorRepository.with_demo_collector()
    container = Container.from_settings(
        Settings(app_env="test", sms_provider="console"),
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=world.shops,
        collector_repo=collectors,
        company_repo=FakeCompanyRepository.with_demo_company(),
        dropoff_query_repo=FakeDropoffQueryRepository(
            dropoffs=world.dropoffs,
            shops=world.shops,
            collectors=collectors,
            ledger=world.ledger,
        ),
        uow_factory=world.uow,
        telemetry_repo=world.telemetry,
        storage=FakeObjectStorage(),
        pipeline=world.executor(),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
        sse_poll_interval_s=0.05,  # Must be longer than the 16 ms clock tick of Windows.
    )
    app = create_app(settings=container.settings, container=container)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1")


def _jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), color=(30, 120, 80)).save(buffer, format="JPEG")
    return buffer.getvalue()


async def _login_shop(client: AsyncClient) -> dict[str, str]:
    sent = await client.post("/auth/otp/request", json={"phone": "01711-000014"})
    login = await client.post(
        "/auth/otp/verify",
        json={"phone": "01711-000014", "code": sent.json()["simulated_code"]},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _login_admin(client: AsyncClient) -> dict[str, str]:
    login = await client.post(
        "/auth/login", json={"email": "admin@phero.example", "password": "phero-admin"}
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _upload(client: AsyncClient, headers: dict[str, str], world: World) -> UUID:
    response = await client.post(
        "/dropoffs",
        headers=headers,
        data={
            "collector_phone": "01712-344521",
            "typed_kg": "2.000",
            "reward": "bkash",
            "idempotency_key": str(uuid4()),
        },
        files={
            "mat_photo": ("mat.jpg", _jpeg(), "image/jpeg"),
            "scale_photo": ("scale.jpg", _jpeg(), "image/jpeg"),
        },
    )
    assert response.status_code == 202, response.text
    world.dropoff_id = UUID(response.json()["id"])
    return world.dropoff_id


async def _events(
    client: AsyncClient, headers: dict[str, str], dropoff_id: UUID
) -> list[tuple[str, dict[str, Any]]]:
    response = await client.get(f"/dropoffs/{dropoff_id}/events", headers=headers)
    blocks = [b.split("\n") for b in response.text.strip().split("\n\n")]
    return [(b[0].removeprefix("event: "), json.loads(b[1].removeprefix("data: "))) for b in blocks]


async def test_upload_shows_every_step_and_the_payment() -> None:
    world = World()
    async with _client(world) as client:
        headers = await _login_shop(client)
        dropoff_id = await _upload(client, headers, world)
        events = await _events(client, headers, dropoff_id)

        steps = [data for name, data in events if name == "step"]
        assert [s["node"] for s in steps][0] == "quality_gate"
        assert [s["node"] for s in steps][-2:] == ["payout", "notify"]
        assert all(s["ms"] >= 0 for s in steps)
        assert events[-2:] == [
            ("payout", {"status": "sent", "amount_bdt": "24.00"}),
            ("done", {"final_status": "paid"}),
        ]


async def test_held_dropoff_is_paid_after_the_admin_approves_at04() -> None:
    world = World(integrity=over_cap())
    async with _client(world) as client:
        shop = await _login_shop(client)
        dropoff_id = await _upload(client, shop, world)
        events = await _events(client, shop, dropoff_id)
        assert events[-1] == ("done", {"final_status": "held"})
        assert world.provider.calls == []

        admin = await _login_admin(client)
        review = await client.post(
            f"/admin/reviews/{dropoff_id}",
            headers=admin,
            json={"decision": "approve", "note": "Weighed again, it is right"},
        )
        assert review.status_code == 200, review.text
        detail = (await client.get(f"/dropoffs/{dropoff_id}", headers=shop)).json()
        assert detail["status"] == "paid"
        assert world.provider.paid_count == 1


async def test_blurred_photo_is_replaced_and_paid_at06() -> None:
    world = World(quality=FakeQualityGate(BLURRED, GOOD))
    async with _client(world) as client:
        shop = await _login_shop(client)
        dropoff_id = await _upload(client, shop, world)
        events = await _events(client, shop, dropoff_id)
        assert events[-1] == ("done", {"final_status": "retake_requested"})

        retake = await client.post(
            f"/dropoffs/{dropoff_id}/retake",
            headers=shop,
            files={"mat_photo": ("mat.jpg", _jpeg(), "image/jpeg")},
        )
        assert retake.status_code == 202, retake.text
        events = await _events(client, shop, dropoff_id)
        assert events[-1] == ("done", {"final_status": "paid"})


async def test_progress_stays_open_while_an_approved_dropoff_is_being_paid() -> None:
    """`approved` is not the end: the shop still has to see the payment."""

    class SlowProvider(FakePayoutProvider):
        async def pay(self, req: Any) -> Any:
            await asyncio.sleep(0.2)
            return await super().pay(req)

    world = World(provider=SlowProvider())
    await world.receive()
    async with _client(world) as client:
        headers = await _login_shop(client)
        run = asyncio.create_task(world.executor().start(world.dropoff_id))
        events = await _events(client, headers, world.dropoff_id)
        await run

    assert events[-1] == ("done", {"final_status": "paid"})
    assert [data["node"] for name, data in events if name == "step"][-1] == "notify"
