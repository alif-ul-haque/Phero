"""Answer one question of a brand about the EPR guideline or its own progress (AG-06, FR-QA)."""

from __future__ import annotations

import time
from collections.abc import Callable
from uuid import UUID

import structlog

from phero.application.ports.assistant import (
    AssistantAnswer,
    AssistantQuestion,
    EprAssistant,
    Lang,
    QaLogRecord,
    QaLogRepository,
)
from phero.application.ports.auth import Principal
from phero.application.ports.brand_queries import BrandQueryRepository
from phero.application.rate_limit import RateLimiter
from phero.application.use_cases.brand_progress import resolve_brand_company_id
from phero.domain.errors import NotFoundError
from phero.domain.services.privacy import mask_personal_data

_logger = structlog.get_logger(__name__)


class AskEprAssistant:
    """Checks the tenant, hides personal data, asks the assistant and logs the result."""

    def __init__(
        self,
        *,
        assistant: EprAssistant,
        brand_query_repo: BrandQueryRepository,
        qa_log: QaLogRepository,
        limiter: RateLimiter,
        timer: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._assistant = assistant
        self._brand_query_repo = brand_query_repo
        self._qa_log = qa_log
        self._limiter = limiter
        self._timer = timer

    async def execute(
        self, principal: Principal, *, question: str, lang: Lang, company_id: UUID | None = None
    ) -> AssistantAnswer:
        company = resolve_brand_company_id(principal, company_id)
        self._limiter.use(principal.user_id)
        if await self._brand_query_repo.get_company_name(company) is None:
            raise NotFoundError("Company not found.")

        started = self._timer()
        text = mask_personal_data(question.strip())
        answer = await self._assistant.answer(AssistantQuestion(text, lang, company))
        record = QaLogRecord(
            company_id=company,
            user_id=principal.user_id,
            question=text,
            answer=answer,
            latency_ms=round((self._timer() - started) * 1000),
        )
        try:
            await self._qa_log.add(record)
        except Exception as exc:
            _logger.error("qa_log_failed", error=type(exc).__name__)
        return answer
