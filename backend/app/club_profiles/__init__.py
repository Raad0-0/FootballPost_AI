"""Club profiles registry and loader."""

import os
from app.club_profiles.base import ClubProfile
from app.club_profiles.southampton import SOUTHAMPTON_PROFILE

# Registry of available club profiles
PROFILES: dict[str, ClubProfile] = {
    "southampton": SOUTHAMPTON_PROFILE,
}


def get_active_profile(profile_key: str | None = None) -> ClubProfile:
    """Retrieve the active club profile for the application.

    Defaults to 'southampton' for Phase 1.
    Can be overridden via ACTIVE_CLUB_PROFILE environment variable.
    """
    key = (profile_key or os.getenv("ACTIVE_CLUB_PROFILE", "southampton")).strip().lower()
    return PROFILES.get(key, SOUTHAMPTON_PROFILE)
