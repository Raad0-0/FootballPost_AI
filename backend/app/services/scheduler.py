"""Background scheduler for periodic live match monitoring."""

from datetime import datetime, timedelta, timezone
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import ClubWorkspace, Match
from app.providers.mock_provider import get_football_provider
from app.services.match_service import monitor_live_match_for_workspace
from app.services.news_service import fetch_and_cache_club_news

logger = logging.getLogger("clubpost.scheduler")

scheduler = BackgroundScheduler()


def poll_active_matches() -> None:
    """Scheduled task that queries active matches and processes live updates."""
    db: Session = SessionLocal()
    now_utc = datetime.now(timezone.utc)
    try:
        workspaces = db.query(ClubWorkspace).all()
        for ws in workspaces:
            if ws.tracked_teams:
                # Smart Matchday Filter: Only consume background API calls if a match is
                # currently live or kicking off / concluding within +/- 3 hours.
                has_active_window = (
                    db.query(Match)
                    .filter(
                        Match.workspace_id == ws.id,
                        (
                            Match.status.in_(["live", "1h", "2h", "ht", "in_play"])
                            | (
                                (Match.kickoff_time >= now_utc - timedelta(hours=3))
                                & (Match.kickoff_time <= now_utc + timedelta(hours=3))
                            )
                        ),
                    )
                    .first()
                )
                if not has_active_window:
                    continue

                try:
                    ws_provider = get_football_provider(ws)
                    match, drafts = monitor_live_match_for_workspace(
                        db=db,
                        workspace=ws,
                        provider=ws_provider,
                        is_manual=False,
                    )
                    if drafts:
                        logger.info(
                            "Workspace %s (%s): %d new draft(s) created for match %s",
                            ws.id,
                            ws.workspace_name,
                            len(drafts),
                            match.id if match else "N/A",
                        )
                except Exception as ex:
                    logger.warning("Error monitoring match for workspace %s: %s", ws.id, ex)
    finally:
        db.close()


def poll_club_news() -> None:
    """Scheduled task that queries dedicated sources every 30 minutes."""
    db: Session = SessionLocal()
    try:
        workspaces = db.query(ClubWorkspace).all()
        for ws in workspaces:
            try:
                fetch_and_cache_club_news(db, ws, force_refresh=True)
            except Exception as ex:
                logger.warning("Error routine polling news for workspace %s: %s", ws.id, ex)
    finally:
        db.close()


def start_scheduler() -> None:
    """Start the background scheduler if not already running."""
    if not scheduler.running:
        interval_secs = max(30, settings.LIVE_POLL_INTERVAL_SECONDS)
        scheduler.add_job(
            poll_active_matches,
            "interval",
            seconds=interval_secs,
            id="live_match_poll_job",
            replace_existing=True,
        )
        scheduler.add_job(
            poll_club_news,
            "interval",
            seconds=1800,  # every 30 minutes
            id="routine_news_poll_job",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Background match monitoring & routine news scheduler started.")


def stop_scheduler() -> None:
    """Shut down the background scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Background match monitoring scheduler stopped.")

