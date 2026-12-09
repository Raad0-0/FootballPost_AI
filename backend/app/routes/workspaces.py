"""Workspace management routes with strict tenant isolation.

Every workspace operation verifies that the authenticated user is the owner.
A user cannot access, modify, or delete another user's workspace.
"""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import ClubWorkspace, User
from app.routes.auth import get_current_user
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def to_workspace_response(workspace: ClubWorkspace) -> WorkspaceResponse:
    """Format workspace response model, populating key presence flags."""
    has_key = bool(workspace.gemini_api_key or settings.GEMINI_API_KEY)
    has_fb_key = bool(
        workspace.football_api_key
        or settings.API_SPORTS_KEY
        or settings.API_FOOTBALL_KEY
        or settings.FOOTBALL_DATA_API_KEY
    )
    return WorkspaceResponse(
        id=workspace.id,
        owner_user_id=workspace.owner_user_id,
        workspace_name=workspace.workspace_name,
        default_hashtags=workspace.default_hashtags or "",
        default_language=workspace.default_language or "english",
        default_tone=workspace.default_tone or "hype",
        has_gemini_key=has_key,
        has_football_key=has_fb_key,
        football_provider=workspace.football_provider or settings.FOOTBALL_PROVIDER or "auto",
        created_at=workspace.created_at,
    )


def get_current_workspace(
    workspace_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClubWorkspace:
    """Dependency that retrieves a workspace and verifies the current user owns it.

    Returns 404 if the workspace does not exist or belongs to another user,
    preventing ID enumeration across tenants.
    """
    workspace = (
        db.query(ClubWorkspace)
        .filter(
            ClubWorkspace.id == workspace_id,
            ClubWorkspace.owner_user_id == current_user.id,
        )
        .first()
    )
    if workspace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        )
    return workspace


@router.get(
    "",
    response_model=list[WorkspaceResponse],
    summary="List all workspaces owned by current user",
)
def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkspaceResponse]:
    """Return all club workspaces owned by the authenticated user."""
    workspaces = (
        db.query(ClubWorkspace)
        .filter(ClubWorkspace.owner_user_id == current_user.id)
        .order_by(ClubWorkspace.created_at.asc())
        .all()
    )
    return [to_workspace_response(w) for w in workspaces]


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workspace",
)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    """Create a new club workspace owned by the authenticated user.

    Strictly enforces a limit of 2 clubs per account.
    """
    existing_count = (
        db.query(ClubWorkspace)
        .filter(ClubWorkspace.owner_user_id == current_user.id)
        .count()
    )
    if existing_count >= 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account limit reached: You can track a maximum of 2 clubs per account. Please remove an existing club before adding another.",
        )

    workspace = ClubWorkspace(
        owner_user_id=current_user.id,
        workspace_name=payload.workspace_name,
        default_hashtags=payload.default_hashtags or "",
        default_language=payload.default_language or "english",
        default_tone=payload.default_tone or "hype",
        gemini_api_key=payload.gemini_api_key or None,
        football_api_key=payload.football_api_key or None,
        football_provider=payload.football_provider or "auto",
    )
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return to_workspace_response(workspace)


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Get details of a specific workspace",
)
def get_workspace(
    workspace: ClubWorkspace = Depends(get_current_workspace),
) -> WorkspaceResponse:
    """Return workspace details if owned by current user."""
    return to_workspace_response(workspace)


@router.patch(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    summary="Update workspace settings or rename",
)
def update_workspace(
    payload: WorkspaceUpdate,
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> WorkspaceResponse:
    """Update name, hashtags, default tone/language, or Gemini API key for a workspace."""
    if payload.workspace_name is not None:
        workspace.workspace_name = payload.workspace_name
    if payload.default_hashtags is not None:
        workspace.default_hashtags = payload.default_hashtags
    if payload.default_language is not None:
        workspace.default_language = payload.default_language
    if payload.default_tone is not None:
        workspace.default_tone = payload.default_tone
    if payload.gemini_api_key is not None:
        workspace.gemini_api_key = payload.gemini_api_key.strip() or None
    if payload.football_api_key is not None:
        workspace.football_api_key = payload.football_api_key.strip() or None
    if payload.football_provider is not None:
        workspace.football_provider = payload.football_provider.strip() or "auto"

    db.commit()
    db.refresh(workspace)
    return to_workspace_response(workspace)


@router.delete(
    "/{workspace_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a workspace",
)
def delete_workspace(
    workspace: ClubWorkspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
) -> None:
    """Delete a workspace owned by current user."""
    db.delete(workspace)
    db.commit()
    return None


class FootballApiTestRequest(BaseModel):
    provider: str | None = None
    api_key: str | None = None


@router.post(
    "/{workspace_id}/test-football-api",
    summary="Test connectivity with chosen football provider",
)
def test_football_provider_connection(
    payload: FootballApiTestRequest | None = None,
    workspace: ClubWorkspace = Depends(get_current_workspace),
) -> dict[str, Any]:
    """Test connection and credentials for a football provider (API-Sports or Football-Data.org)."""
    from app.providers.mock_provider import resolve_football_provider

    prov_name = payload.provider if (payload and payload.provider) else workspace.football_provider
    key = payload.api_key if (payload and payload.api_key) else workspace.football_api_key
    prov = resolve_football_provider(workspace_key=key, workspace_provider=prov_name)
    return prov.test_connection()

