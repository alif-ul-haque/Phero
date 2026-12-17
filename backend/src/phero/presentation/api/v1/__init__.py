"""Versioned API v1 router mounting all P0 endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from phero.presentation.api.v1.admin import router as admin_router
from phero.presentation.api.v1.audit import router as audit_router
from phero.presentation.api.v1.auth import router as auth_router
from phero.presentation.api.v1.brand import router as brand_router
from phero.presentation.api.v1.collectors import router as collectors_router
from phero.presentation.api.v1.dropoffs import router as dropoffs_router
from phero.presentation.api.v1.ledger import router as ledger_router
from phero.presentation.api.v1.meta import router as meta_router
from phero.presentation.api.v1.shops import router as shops_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(shops_router)
router.include_router(collectors_router)
router.include_router(dropoffs_router)
router.include_router(admin_router)
router.include_router(ledger_router)
router.include_router(brand_router)
router.include_router(audit_router)
router.include_router(meta_router)
