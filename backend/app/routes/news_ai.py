"""Routes for RSS news/transfers, dedicated sources management, and Gemini AI post generation."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import ClubWorkspace, User, WorkspaceNewsSource
from app.routes.auth import get_current_user
from app.routes.workspaces import get_current_workspace
from app.schemas.ai import (
    AIPostGenerateRequest,
    AIPostGenerateResponse,
    ClubNewsResponse,
    DeepScoutResponse,
    NewsSourceCreate,
    NewsSourceResponse,
)
from app.services.gemini_service import generate_post_variations
from app.services.news_service import (
    discover_and_save_club_sources,
    fetch_and_cache_club_news,
    run_global_deep_scout,
)

router = APIRouter(prefix="/api/workspaces/{workspace_id}", tags=["news & ai"])


# ---------------------------------------------------------------------------
# Dedicated News & Articles
# ---------------------------------------------------------------------------


@router.get(
    "/news",
    response_model=list[ClubNewsResponse],
    summary="Get club news and transfer rumors with source links",
)
def get_club_news(
    force_refresh: bool = Query(default=False, description="Bypass cache and re-parse live RSS"),
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[ClubNewsResponse]:
    """Fetch real news and transfer stories exclusively from saved dedicated sources for the tracked club."""
    news_items = fetch_and_cache_club_news(db, workspace, force_refresh=force_refresh)
    return [ClubNewsResponse.model_validate(item) for item in news_items]


@router.post(
    "/news/fetch-now",
    response_model=list[ClubNewsResponse],
    summary="Immediately refresh news from dedicated sources",
)
def refresh_news_now(
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[ClubNewsResponse]:
    """Immediately poll dedicated sources and return updated articles."""
    news_items = fetch_and_cache_club_news(db, workspace, force_refresh=True)
    return [ClubNewsResponse.model_validate(item) for item in news_items]


@router.post(
    "/news/deep-scout",
    response_model=DeepScoutResponse,
    summary="Trigger a global deep internet scout for breaking news & transfer rumors",
)
def trigger_deep_scout(
    force: bool = Query(default=False, description="Bypass cooldown (admin/testing)"),
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> DeepScoutResponse:
    """Run an on-demand broad internet sweep for breaking news and transfer stories.

    Enforces a 30-minute cooldown to prevent API and quota abuse.
    """
    success, count, articles, cooldown, msg = run_global_deep_scout(
        db=db, workspace=workspace, force=force
    )
    return DeepScoutResponse(
        success=success,
        new_articles_count=count,
        articles=[ClubNewsResponse.model_validate(a) for a in articles],
        cooldown_seconds_remaining=cooldown,
        message=msg,
    )


# ---------------------------------------------------------------------------
# Dedicated News Sources Management
# ---------------------------------------------------------------------------


@router.get(
    "/sources",
    response_model=list[NewsSourceResponse],
    summary="List dedicated news sources tracked for this club",
)
def list_news_sources(
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> list[NewsSourceResponse]:
    """List all dedicated RSS/web sources configured for this workspace."""
    sources = (
        db.query(WorkspaceNewsSource)
        .filter(WorkspaceNewsSource.workspace_id == workspace.id)
        .all()
    )
    if not sources:
        sources = discover_and_save_club_sources(db, workspace)
    return [NewsSourceResponse.model_validate(s) for s in sources]


@router.post(
    "/sources",
    response_model=NewsSourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a custom news or RSS source for this club",
)
def add_news_source(
    payload: NewsSourceCreate,
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> NewsSourceResponse:
    """Manually add a dedicated club news link (official site, blog, regional paper)."""
    source = WorkspaceNewsSource(
        workspace_id=workspace.id,
        source_name=payload.source_name.strip(),
        source_url=payload.source_url.strip(),
        source_type=payload.source_type,
        is_active=True,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return NewsSourceResponse.model_validate(source)


@router.delete(
    "/sources/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a dedicated news source",
)
def delete_news_source(
    source_id: int,
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> None:
    """Remove a dedicated news source from this workspace."""
    source = (
        db.query(WorkspaceNewsSource)
        .filter(
            WorkspaceNewsSource.id == source_id,
            WorkspaceNewsSource.workspace_id == workspace.id,
        )
        .first()
    )
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="News source not found in this workspace",
        )
    db.delete(source)
    db.commit()


@router.patch(
    "/sources/{source_id}/toggle",
    response_model=NewsSourceResponse,
    summary="Toggle a news source active/inactive",
)
def toggle_news_source(
    source_id: int,
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> NewsSourceResponse:
    """Enable or disable polling for a specific dedicated news source."""
    source = (
        db.query(WorkspaceNewsSource)
        .filter(
            WorkspaceNewsSource.id == source_id,
            WorkspaceNewsSource.workspace_id == workspace.id,
        )
        .first()
    )
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="News source not found in this workspace",
        )
    source.is_active = not source.is_active
    db.commit()
    db.refresh(source)
    return NewsSourceResponse.model_validate(source)


# ---------------------------------------------------------------------------
# AI Post Generation
# ---------------------------------------------------------------------------


@router.post(
    "/ai/generate",
    response_model=AIPostGenerateResponse,
    summary="Generate 3 social media post variations using Gemini AI",
)
async def generate_ai_post(
    payload: AIPostGenerateRequest,
    workspace: ClubWorkspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
) -> AIPostGenerateResponse:
    """Generate 3 post variations (Short, Story, Discussion) in 1 single Gemini request.

    - Tones: 'hype', 'banter', 'professional' (defaults to workspace setting)
    - Languages: 'english', 'banglish', 'bengali' (defaults to workspace setting)
    - Automatically attaches workspace default hashtags.
    - Zero quota waste: Single API request produces all 3 variations!
    """
    effective_tone = (payload.tone or workspace.default_tone or "hype").lower()
    effective_lang = (payload.language or workspace.default_language or "english").lower()
    effective_tags = workspace.default_hashtags if payload.include_hashtags else ""

    active_gemini_key = (
        current_user.gemini_api_key
        or workspace.gemini_api_key
        or settings.GEMINI_API_KEY
    )

    variations = await generate_post_variations(
        context_type=payload.context_type,
        context_data=payload.context_data,
        tone=effective_tone,
        language=effective_lang,
        default_hashtags=effective_tags,
        api_key=active_gemini_key,
    )

    return AIPostGenerateResponse(
        variations=variations,
        tone_used=effective_tone,
        language_used=effective_lang,
        hashtags_appended=effective_tags or "",
    )
