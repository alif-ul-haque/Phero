"""Loads the unit weight of every product from the `skus` table (FR-BRD-03)."""

from __future__ import annotations

from decimal import Decimal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from phero.domain.model.verification import DetectorClass
from phero.domain.services.attribution import SkuWeight, WeightTable
from phero.domain.values import EprCategory
from phero.infrastructure.db.orm import SkuOrm

logger = structlog.get_logger(__name__)

# Used only for a class without any product in `skus`. PROVISIONAL, copied from
# ml/configs/labelmap.yaml (a test keeps both equal); replace with weighed values (DATA-01).
FALLBACK_WEIGHT_G: dict[DetectorClass, Decimal] = {
    DetectorClass.SACHET_PACKET: Decimal("3.0"),
    DetectorClass.POLYTHENE_FILM: Decimal("5.0"),
    DetectorClass.PET_BOTTLE: Decimal("18.0"),
    DetectorClass.CUP_CONTAINER: Decimal("6.0"),
    DetectorClass.STRAW_CUTLERY: Decimal("0.5"),
    DetectorClass.OTHER_HARD: Decimal("6.0"),
}


class SqlWeightTableSource:
    """Reads the table for every drop-off, so a corrected weight counts at once."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def load(self) -> WeightTable:
        async with self._session_factory() as session:
            rows = (await session.execute(select(SkuOrm))).scalars().all()
        skus: list[SkuWeight] = []
        for row in rows:
            try:
                skus.append(
                    SkuWeight(
                        sku_id=row.id,
                        brand_id=row.brand_id,
                        detector_class=DetectorClass(row.detector_class),
                        epr_category=EprCategory(row.epr_category),
                        unit_weight_g=row.unit_weight_g,
                    )
                )
            except ValueError:
                # One bad row must not stop every drop-off.
                logger.warning("sku_weight_ignored", sku_id=str(row.id))
        return WeightTable(skus, fallback_g=FALLBACK_WEIGHT_G)
