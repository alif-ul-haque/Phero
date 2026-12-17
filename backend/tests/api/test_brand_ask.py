"""API tests of `POST /brand/ask` (AG-06, FR-QA-01..05)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from httpx import ASGITransport, AsyncClient, Response

from phero.application.ports.assistant import AssistantAnswer
from phero.config import Settings
from phero.container import Container
from phero.domain.services.answer_guards import Fact
from phero.infrastructure.ai.load_clauses import read_clauses
from phero.infrastructure.auth import PyJwtTokenService
from phero.presentation.main import create_app
from tests.fakes.assistant import CLAUSES_FILE, FakeAssistant, FakeQaLog
from tests.fakes.auth import (
    DEMO_COMPANY_A_ID,
    DEMO_COMPANY_B_ID,
    FakeAuthRepository,
    FakePasswordHasher,
)
from tests.fakes.brand_queries import FakeBrandQueryRepository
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

BRAND = ("brand@shonali.example", "shonali2026")
ADMIN = ("admin@phero.example", "phero-admin")
ANSWER = AssistantAnswer(
    text="No [EPR-1(2)].",
    citations=(read_clauses(CLAUSES_FILE)[0],),
    facts=(Fact("collected_kg_flexible", "750", "kg"),),
    numbers_ok=True,
    citations_ok=True,
    attempts=1,
    fallback=False,
    refused=False,
    model="scripted",
)


class App:
    """The API with a fake assistant and a fake log."""

    def __init__(self, *, log: FakeQaLog | None = None, per_minute: int = 10) -> None:
        settings = Settings(app_env="test", sms_provider="console", qa_questions_per_min=per_minute)
        self.assistant = FakeAssistant(ANSWER)
        self.log = log or FakeQaLog()
        shops = FakeShopRepository.with_demo_shop()
        companies = FakeCompanyRepository.with_demo_company()
        dropoffs = FakeDropoffRepository(shops=shops)
        self.tokens = PyJwtTokenService(secret=settings.jwt_secret)
        container = Container.from_settings(
            settings,
            auth_repo=FakeAuthRepository.with_demo_users(),
            shop_repo=shops,
            collector_repo=FakeCollectorRepository.with_demo_collector(),
            company_repo=companies,
            brand_query_repo=FakeBrandQueryRepository.with_demo_catalog(
                companies=companies, shops=shops, dropoffs=dropoffs
            ),
            uow_factory=lambda: FakeUnitOfWork(
                dropoffs=dropoffs, ledger=FakeLedgerRepository(), outbox=FakeOutboxRepository()
            ),
            storage=FakeObjectStorage(),
            password_hasher=FakePasswordHasher(),
            token_service=self.tokens,
            sms_sender=FakeSmsSender(),
            assistant=self.assistant,
            qa_log=self.log,
            clock=lambda: datetime(2026, 12, 17, tzinfo=UTC),
        )
        self._app = create_app(settings=settings, container=container)

    async def ask(self, token: str | None, body: dict[str, Any], query: str = "") -> Response:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        transport = ASGITransport(app=self._app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(f"/api/v1/brand/ask{query}", json=body, headers=headers)

    async def login(self, email: str, password: str) -> str:
        transport = ASGITransport(app=self._app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            reply = await client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}
            )
        return str(reply.json()["access_token"])


async def test_a_brand_gets_a_cited_answer_and_the_question_is_logged() -> None:
    app = App()
    token = await app.login(*BRAND)
    reply = await app.ask(token, {"question": " Is it so? Call 01712344521 ", "lang": "en"})

    assert reply.status_code == 200
    body = reply.json()
    assert body["answer"] == "No [EPR-1(2)]."
    assert body["citations"][0]["ref"] == "EPR-1(2)"
    assert body["citations"][0]["source"].startswith("https://")
    assert body["facts"] == [{"name": "collected_kg_flexible", "value": "750", "unit": "kg"}]
    assert body["guard"] == {
        "numbers_ok": True,
        "citations_ok": True,
        "attempts": 1,
        "fallback": False,
    }
    question = app.assistant.questions[0]
    assert question.company_id == DEMO_COMPANY_A_ID
    assert question.text == "Is it so? Call [number]"
    assert app.log.records[0].question == question.text
    assert app.log.records[0].company_id == DEMO_COMPANY_A_ID


async def test_a_brand_cannot_ask_for_another_company() -> None:
    app = App()
    token = await app.login(*BRAND)
    reply = await app.ask(token, {"question": "Progress?"}, f"?company_id={DEMO_COMPANY_B_ID}")
    assert reply.status_code == 404
    assert app.assistant.questions == []


async def test_login_is_required_and_an_admin_must_name_a_company() -> None:
    app = App()
    assert (await app.ask(None, {"question": "Progress?"})).status_code == 401
    admin = await app.login(*ADMIN)
    assert (await app.ask(admin, {"question": "Progress?"})).status_code == 422
    reply = await app.ask(admin, {"question": "Progress?"}, f"?company_id={DEMO_COMPANY_A_ID}")
    assert reply.status_code == 200
    unknown = "?company_id=00000000-0000-0000-0000-00000000dead"
    assert (await app.ask(admin, {"question": "Progress?"}, unknown)).status_code == 404


async def test_bad_questions_are_refused() -> None:
    app = App()
    token = await app.login(*BRAND)
    for body in ({"question": ""}, {"question": "x" * 501}, {"question": "Hello?", "lang": "fr"}):
        assert (await app.ask(token, body)).status_code == 422


async def test_too_many_questions_are_stopped() -> None:
    app = App(per_minute=2)
    token = await app.login(*BRAND)
    codes = [(await app.ask(token, {"question": "Progress?"})).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert (await app.ask(token, {"question": "Progress?"})).json()["code"] == "RATE_LIMITED"


async def test_a_broken_log_does_not_cost_the_answer() -> None:
    app = App(log=FakeQaLog(broken=True))
    token = await app.login(*BRAND)
    assert (await app.ask(token, {"question": "Progress?"})).status_code == 200
