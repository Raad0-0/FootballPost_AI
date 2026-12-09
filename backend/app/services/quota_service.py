"""API Quota Management Service.

Tracks API consumption in `api_usage_logs` and enforces daily limits:
- < 70%: OK
- 70% - 89%: Warning
- 90% - 99%: Critical Warning
- 100%: Blocked (throws HTTP 429)
"""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
import time as pytime
from typing import Any
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import ApiQuotaSetting, ApiUsageLog


# In-memory sliding window for Football-Data.org (10 requests / 60-second limit)
_FOOTBALL_DATA_WINDOW: deque[float] = deque()
_LAST_FOOTBALL_DATA_HEADERS: dict[str, Any] = {
    "available": 10,
    "reset_seconds": 60,
    "updated_at": 0.0,
}


def record_football_data_request(
    endpoint: str = "",
    status_code: int = 200,
    available_minute: int | None = None,
    reset_seconds: int | None = None,
) -> None:
    """Record an authentic Football-Data.org request and update live sliding window."""
    now = pytime.time()
    _FOOTBALL_DATA_WINDOW.append(now)

    # Evict timestamps older than 60s
    while _FOOTBALL_DATA_WINDOW and (now - _FOOTBALL_DATA_WINDOW[0]) > 60.0:
        _FOOTBALL_DATA_WINDOW.popleft()

    if available_minute is not None:
        _LAST_FOOTBALL_DATA_HEADERS["available"] = available_minute
    else:
        _LAST_FOOTBALL_DATA_HEADERS["available"] = max(0, 10 - len(_FOOTBALL_DATA_WINDOW))

    if reset_seconds is not None:
        _LAST_FOOTBALL_DATA_HEADERS["reset_seconds"] = reset_seconds
    else:
        oldest = _FOOTBALL_DATA_WINDOW[0] if _FOOTBALL_DATA_WINDOW else now
        _LAST_FOOTBALL_DATA_HEADERS["reset_seconds"] = max(1, int(60.0 - (now - oldest)))

    _LAST_FOOTBALL_DATA_HEADERS["updated_at"] = now


@dataclass
class QuotaStatus:
    """Represents current provider quota health."""

    daily_limit: int
    used_today: int
    remaining: int
    percentage: float
    status: str  # "ok", "warning", "critical", "blocked"
    warning_message: str | None = None


def get_daily_limit(db: Session, provider_name: str = "mock") -> int:
    """Retrieve daily quota limit for a provider from DB or default config."""
    quota_setting = (
        db.query(ApiQuotaSetting)
        .filter(ApiQuotaSetting.provider_name == provider_name)
        .first()
    )
    if quota_setting:
        return quota_setting.daily_limit
    return settings.API_DAILY_LIMIT


def get_quota_status(db: Session, provider_name: str = "mock") -> QuotaStatus:
    """Calculate today's usage and return current quota status."""
    daily_limit = get_daily_limit(db, provider_name)

    # Start of today in UTC
    now_utc = datetime.now(timezone.utc)
    today_start = datetime.combine(now_utc.date(), time.min, tzinfo=timezone.utc)

    # Count successful/attempted calls today
    used_today = (
        db.query(func.count(ApiUsageLog.id))
        .filter(
            ApiUsageLog.provider_name == provider_name,
            ApiUsageLog.created_at >= today_start,
            ApiUsageLog.status != "blocked",
        )
        .scalar()
        or 0
    )

    remaining = max(0, daily_limit - used_today)
    percentage = round((used_today / daily_limit) * 100, 1) if daily_limit > 0 else 100.0

    warning_msg = None
    if percentage >= 100.0 or remaining == 0:
        quota_state = "blocked"
        warning_msg = (
            f"🚫 Daily API limit reached ({used_today}/{daily_limit} calls). "
            "Live updates and manual fetching are paused until the quota resets. "
            "Saved drafts are still available."
        )
    elif percentage >= 90.0:
        quota_state = "critical"
        warning_msg = (
            f"🔴 API usage critical: {used_today} / {daily_limit} calls used today ({percentage}%). "
            "Auto-refresh will stop at limit. Use manual fetching sparingly."
        )
    elif percentage >= 70.0:
        quota_state = "warning"
        warning_msg = (
            f"⚠️ API usage warning: {used_today} / {daily_limit} calls used today ({percentage}%). "
            "Live auto-refresh is active, but limit is approaching."
        )
    else:
        quota_state = "ok"

    return QuotaStatus(
        daily_limit=daily_limit,
        used_today=used_today,
        remaining=remaining,
        percentage=percentage,
        status=quota_state,
        warning_message=warning_msg,
    )


def record_api_call(
    db: Session,
    provider_name: str,
    endpoint: str,
    status_str: str = "success",
    workspace_id: int | None = None,
) -> ApiUsageLog:
    """Log an API call in the database."""
    log_entry = ApiUsageLog(
        workspace_id=workspace_id,
        provider_name=provider_name,
        endpoint=endpoint,
        status=status_str,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def enforce_quota_or_raise(
    db: Session,
    provider_name: str = "mock",
    workspace_id: int | None = None,
) -> QuotaStatus:
    """Verify that the daily quota has not been exceeded.

    If 100% exhausted, records a 'blocked' log entry and raises HTTP 429.
    """
    quota = get_quota_status(db, provider_name)
    if quota.status == "blocked":
        record_api_call(
            db,
            provider_name=provider_name,
            endpoint="quota_check",
            status_str="blocked",
            workspace_id=workspace_id,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=quota.warning_message or "Daily API quota limit reached. Fetching is paused until midnight UTC.",
        )
    return quota


def get_multi_provider_quota_status(db: Session) -> dict[str, Any]:
    """Return detailed multi-provider quota health, highlighting Football-Data.org's minute rate limit."""
    now_utc = datetime.now(timezone.utc)
    today_start = datetime.combine(now_utc.date(), time.min, tzinfo=timezone.utc)
    now_ts = pytime.time()

    # 1. Clean sliding window
    while _FOOTBALL_DATA_WINDOW and (now_ts - _FOOTBALL_DATA_WINDOW[0]) > 60.0:
        _FOOTBALL_DATA_WINDOW.popleft()

    one_min_ago = now_utc - timedelta(seconds=60)
    db_calls_last_minute = (
        db.query(func.count(ApiUsageLog.id))
        .filter(
            ApiUsageLog.provider_name.in_(["football-data", "football-data.org"]),
            ApiUsageLog.created_at >= one_min_ago,
            ApiUsageLog.status != "blocked",
        )
        .scalar()
        or 0
    )
    window_count = max(len(_FOOTBALL_DATA_WINDOW), db_calls_last_minute)

    # Calculate remaining & reset seconds
    fd_limit = 10
    fd_remaining = max(0, fd_limit - window_count)
    if (now_ts - _LAST_FOOTBALL_DATA_HEADERS.get("updated_at", 0.0)) < 60.0:
        header_avail = _LAST_FOOTBALL_DATA_HEADERS.get("available")
        if header_avail is not None:
            fd_remaining = min(fd_remaining, header_avail)

    fd_pct = round(((fd_limit - fd_remaining) / fd_limit) * 100, 1)

    if _FOOTBALL_DATA_WINDOW:
        oldest_ts = _FOOTBALL_DATA_WINDOW[0]
        fd_reset_sec = max(1, int(60.0 - (now_ts - oldest_ts)))
    else:
        fd_reset_sec = 60

    if fd_pct >= 100.0 or fd_remaining == 0:
        fd_status = "blocked"
        fd_warning = f"🚫 Football-Data limit reached (10/10 calls in 60s). Resets in {fd_reset_sec}s."
    elif fd_pct >= 85.0:
        fd_status = "critical"
        fd_warning = f"🔴 Football-Data usage critical ({10 - fd_remaining}/10 in 60s). Resets in {fd_reset_sec}s."
    elif fd_pct >= 65.0:
        fd_status = "warning"
        fd_warning = f"⚠️ Football-Data warning ({10 - fd_remaining}/10 in 60s). Space calls to avoid 429 lockout."
    else:
        fd_status = "ok"
        fd_warning = None

    # Count today's totals
    fd_today = (
        db.query(func.count(ApiUsageLog.id))
        .filter(
            ApiUsageLog.provider_name.in_(["football-data", "football-data.org"]),
            ApiUsageLog.created_at >= today_start,
            ApiUsageLog.status != "blocked",
        )
        .scalar()
        or 0
    )

    sportapi_today = (
        db.query(func.count(ApiUsageLog.id))
        .filter(
            ApiUsageLog.provider_name == "sportapi",
            ApiUsageLog.created_at >= today_start,
            ApiUsageLog.status != "blocked",
        )
        .scalar()
        or 0
    )

    gemini_today = (
        db.query(func.count(ApiUsageLog.id))
        .filter(
            ApiUsageLog.provider_name == "gemini",
            ApiUsageLog.created_at >= today_start,
            ApiUsageLog.status != "blocked",
        )
        .scalar()
        or 0
    )

    sportapi_limit = 500
    sportapi_rem = max(0, sportapi_limit - sportapi_today)
    sportapi_pct = round((sportapi_today / sportapi_limit) * 100, 1) if sportapi_limit > 0 else 0.0

    return {
        # Primary Root (Footballdata.org focus as requested)
        "daily_limit": fd_limit,
        "used_today": fd_today,
        "remaining": fd_remaining,
        "percentage": fd_pct,
        "status": fd_status,
        "warning_message": fd_warning,

        # Multi-provider payload
        "primary_provider": "football-data.org",
        "primary_percentage": fd_pct,
        "primary_remaining": fd_remaining,
        "primary_limit": fd_limit,
        "primary_label": "Football-Data.org (10/min Free Tier)",

        "football_data": {
            "name": "Football-Data.org",
            "minute_limit": fd_limit,
            "used_minute": fd_limit - fd_remaining,
            "remaining_minute": fd_remaining,
            "percentage": fd_pct,
            "resets_in_seconds": fd_reset_sec,
            "used_today": fd_today,
            "daily_limit": 500,
            "status": fd_status,
            "warning_message": fd_warning,
            "notes": "Strict 10 requests/minute free-tier ceiling",
        },
        "sportapi": {
            "name": "SportAPI.ai",
            "used_today": sportapi_today,
            "daily_limit": sportapi_limit,
            "remaining": sportapi_rem,
            "percentage": sportapi_pct,
            "resets_at": "00:00 UTC",
            "status": "ok" if sportapi_pct < 85 else "warning",
            "notes": "Live match center & verified statistics",
        },
        "gemini": {
            "name": "Google Gemini AI",
            "used_today": gemini_today,
            "daily_limit": 1500,
            "rpm_limit": 15,
            "status": "ok",
            "notes": "AI Draft Studio (1,500 calls/day free tier)",
        },
        "last_updated": now_utc.isoformat(),
    }


def reset_today_usage_logs(db: Session) -> dict[str, Any]:
    """Reset today's usage logs and sliding windows immediately."""
    now_utc = datetime.now(timezone.utc)
    today_start = datetime.combine(now_utc.date(), time.min, tzinfo=timezone.utc)
    db.query(ApiUsageLog).filter(ApiUsageLog.created_at >= today_start).delete()
    db.commit()
    _FOOTBALL_DATA_WINDOW.clear()
    _LAST_FOOTBALL_DATA_HEADERS["available"] = 10
    _LAST_FOOTBALL_DATA_HEADERS["reset_seconds"] = 60
    _LAST_FOOTBALL_DATA_HEADERS["updated_at"] = pytime.time()
    return get_multi_provider_quota_status(db)


