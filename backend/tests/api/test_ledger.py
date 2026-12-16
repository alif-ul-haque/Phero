"""API tests for BE-06: ledger browse, public verify, AT-10 tamper detection, and E7."""

from __future__ import annotations

import random
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from phero.config import Settings
from phero.container import Container
from phero.domain.model.ledger import LedgerEvent
from phero.domain.values import LedgerEventType
from phero.presentation.errors import PROBLEM_JSON_MEDIA_TYPE
from phero.presentation.main import create_app
from tests.fakes.auth import FakeAuthRepository, FakePasswordHasher
from tests.fakes.dropoffs import FakeDropoffRepository
from tests.fakes.ledger import FakeLedgerRepository
from tests.fakes.network import (
    FakeCollectorRepository,
    FakeCompanyRepository,
    FakeShopRepository,
)
from tests.fakes.outbox import FakeOutboxRepository
from tests.fakes.sms import FakeSmsSender
from tests.fakes.storage import FakeObjectStorage
from tests.fakes.uow import FakeUnitOfWork


def _build_env() -> tuple[Container, FakeLedgerRepository]:
    settings = Settings(app_env="test", sms_provider="console")
    dropoffs_repo = FakeDropoffRepository()
    ledger_repo = FakeLedgerRepository()
    outbox_repo = FakeOutboxRepository()

    def _uow_factory() -> FakeUnitOfWork:
        return FakeUnitOfWork(dropoffs=dropoffs_repo, ledger=ledger_repo, outbox=outbox_repo)

    container = Container.from_settings(
        settings,
        auth_repo=FakeAuthRepository.with_demo_users(),
        shop_repo=FakeShopRepository.with_demo_shop(),
        collector_repo=FakeCollectorRepository.with_demo_collector(),
        company_repo=FakeCompanyRepository.with_demo_company(),
        uow_factory=_uow_factory,
        storage=FakeObjectStorage(),
        password_hasher=FakePasswordHasher(),
        sms_sender=FakeSmsSender(),
    )
    return container, ledger_repo


async def test_ledger_admin_browse_pagination_and_public_verify_at10() -> None:
    container, ledger_repo = _build_env()
    for idx in range(1, 6):
        await ledger_repo.append(
            LedgerEvent(
                event_type=LedgerEventType.DROPOFF_ACCEPTED,
                entity_type="dropoff",
                entity_id=uuid4(),
                payload={
                    "dropoff_code": f"D-{1040 + idx}",
                    "shop_code": "S-014",
                    "typed_kg": f"{idx}.500",
                },
                image_sha256=(f"{idx:064x}",),
            )
        )

    app = create_app(settings=container.settings, container=container)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated /ledger -> 401; non-admin -> 403.
            assert (await client.get("/api/v1/ledger")).status_code == 401
            brand_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "brand@shonali.example", "password": "shonali2026"},
            )
            brand_headers = {"Authorization": f"Bearer {brand_login.json()['access_token']}"}
            assert (await client.get("/api/v1/ledger", headers=brand_headers)).status_code == 403

            admin_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "admin@phero.example", "password": "phero-admin"},
            )
            admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

            # Paginated admin browse: 2 entries per page over 5 total entries.
            p1 = await client.get("/api/v1/ledger?from_seq=1&limit=2", headers=admin_headers)
            assert p1.status_code == 200
            assert [item["seq"] for item in p1.json()["items"]] == [1, 2]
            assert p1.json()["next_cursor"] == "3"

            p2 = await client.get("/api/v1/ledger?from_seq=3&limit=5", headers=admin_headers)
            assert p2.status_code == 200
            assert [item["seq"] for item in p2.json()["items"]] == [3, 4, 5]
            assert p2.json()["next_cursor"] is None

            # Public /ledger/verify works without auth on full chain and sub-range.
            v_all = await client.get("/api/v1/ledger/verify")
            assert v_all.status_code == 200
            assert v_all.json()["ok"] is True
            assert v_all.json()["checked"] == 5
            assert v_all.json()["latest_seq"] == 5

            v_sub = await client.get("/api/v1/ledger/verify?from=2&to=4")
            assert v_sub.status_code == 200
            assert v_sub.json()["ok"] is True
            assert v_sub.json()["checked"] == 3

            # Invalid sequence range -> 422 problem+json.
            bad_range = await client.get("/api/v1/ledger/verify?from=5&to=2")
            assert bad_range.status_code == 422
            assert bad_range.headers["content-type"].startswith(PROBLEM_JSON_MEDIA_TYPE)
            assert bad_range.json()["code"] == "INVALID_SEQ_RANGE"

            # AT-10: Tampering row seq=3 is caught at first_broken_seq == 3.
            ledger_repo.tamper_payload(
                3,
                {"dropoff_code": "D-1043", "shop_code": "S-014", "typed_kg": "999.000"},
            )
            v_broken = await client.get("/api/v1/ledger/verify")
            assert v_broken.status_code == 200
            assert v_broken.json()["ok"] is False
            assert v_broken.json()["first_broken_seq"] == 3


async def test_experiment_e7_100_random_single_row_tamper_edits_100pct_detected() -> None:
    """E7 (buildplan §5.9): 100 random single-row edits must be detected at the exact seq."""
    _container, ledger_repo = _build_env()
    for idx in range(1, 101):
        await ledger_repo.append(
            LedgerEvent(
                event_type=LedgerEventType.DROPOFF_ACCEPTED,
                entity_type="dropoff",
                entity_id=uuid4(),
                payload={"dropoff_code": f"D-{idx:04d}", "typed_kg": f"{(idx % 9) + 1}.250"},
            )
        )

    baseline_snapshot = ledger_repo.snapshot()
    rng = random.Random(20261215)
    detected = 0

    for trial in range(100):
        ledger_repo.restore(baseline_snapshot)
        baseline_snapshot = ledger_repo.snapshot()
        target_seq = rng.randint(1, 100)
        ledger_repo.tamper_payload(
            target_seq,
            {"dropoff_code": f"D-{target_seq:04d}", "typed_kg": f"{trial + 500}.000"},
        )
        res = await ledger_repo.verify(from_seq=1, to_seq=100)
        if not res.ok and res.first_broken_seq == target_seq:
            detected += 1

    assert detected == 100
