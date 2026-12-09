"""API usage tracking routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.quota_service import (
    get_multi_provider_quota_status,
    reset_today_usage_logs,
)

router = APIRouter(prefix="/api", tags=["usage"])


@router.get("/usage", summary="Get multi-provider API quota and rate-limit statistics")
def get_usage(db: Session = Depends(get_db)) -> dict:
    """Return real-time multi-provider quota health, highlighting Football-Data.org's minute rate limit."""
    return get_multi_provider_quota_status(db)


@router.post("/usage/reset", summary="Reset today's API usage logs and sliding window")
def reset_usage(db: Session = Depends(get_db)) -> dict:
    """Clear today's usage logs and reset sliding rate-limit windows."""
    return reset_today_usage_logs(db)

