"""Dynamic Bridge Service linking Football-Data.org and SportAPI.ai."""

import logging
import re
from typing import Any

from app.db.models import User
from app.providers.base import DEFAULT_POPULAR_LEAGUES, ProviderLeague, ProviderTeam
from app.providers.mock_provider import get_football_provider
from app.providers.sportapi_provider import KNOWN_SPORTAPI_SLUGS, SportApiProvider

logger = logging.getLogger("clubpost.bridge")

# Module-level 24h cache for bridged league rosters: code -> list[ProviderTeam]
_BRIDGED_LEAGUE_CACHE: dict[str, list[ProviderTeam]] = {}


def normalize_slug(text: str) -> str:
    """Normalize club name into a clean, comparison-ready slug."""
    s = text.lower().strip()
    # Strip common club suffixes and prefixes
    for drop in [
        "fc ", "afc ", "cf ", " club", " fc", " afc", " cf", "sc ", " sc",
        "ac ", " ac", "bvb ", "bvb", "as ", " as", "ss ", " ss", "rc ", " rc",
    ]:
        s = s.replace(drop, " ")
    # Replace special characters and extra spaces
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def find_league_config(league_code_or_id: str) -> dict[str, Any] | None:
    """Resolve league dictionary from DEFAULT_POPULAR_LEAGUES."""
    target = league_code_or_id.strip()
    target_lower = target.lower()

    for l in DEFAULT_POPULAR_LEAGUES:
        if (
            l["id"].lower() == target_lower
            or l["code"].lower() == target_lower
            or l.get("fd_code", "").lower() == target_lower
            or l.get("sportapi_id") == target
            or l.get("name", "").lower() == target_lower
        ):
            return l
    return None


def get_all_supported_leagues() -> list[ProviderLeague]:
    """Return the 12 Tier-One supported leagues with text country badges."""
    return [
        ProviderLeague(
            id=l["code"],
            name=l["name"],
            country=l["country"],
            country_badge=l.get("country_badge", l.get("flag", "SOC")),
            slug=l["code"],
            flag=l.get("country_badge", l.get("flag", "SOC")),
            fd_code=l["fd_code"],
            sportapi_id=l["sportapi_id"],
        )
        for l in DEFAULT_POPULAR_LEAGUES
    ]


def get_bridged_league_teams(
    league_code_or_id: str,
    user: User | None = None,
) -> list[ProviderTeam]:
    """Fetch official teams for a league and dynamically bridge Football-Data and SportAPI IDs."""
    cfg = find_league_config(league_code_or_id)
    if not cfg:
        # Default to Premier League if unknown
        cfg = DEFAULT_POPULAR_LEAGUES[0]

    cache_key = cfg["code"]
    if cache_key in _BRIDGED_LEAGUE_CACHE and _BRIDGED_LEAGUE_CACHE[cache_key]:
        return _BRIDGED_LEAGUE_CACHE[cache_key]

    fd_code = cfg["fd_code"]
    sportapi_league_id = cfg["sportapi_id"]
    comp_name = cfg["name"]
    country_name = cfg["country"]

    # 1. Resolve providers
    fd_provider = None
    sportapi_provider = None

    # Load from user or global env
    user_fd_key = getattr(user, "football_data_key", None) if user else None
    user_sp_key = getattr(user, "sportapi_key", None) if user else None

    from app.core.config import settings

    fd_api_key = user_fd_key or settings.FOOTBALL_DATA_API_KEY
    if fd_api_key and fd_api_key.strip():
        from app.providers.football_data_org import FootballDataOrgProvider
        fd_provider = FootballDataOrgProvider(api_key=fd_api_key)

    sp_api_key = user_sp_key or settings.SPORTAPI_KEY
    if sp_api_key and sp_api_key.strip():
        sportapi_provider = SportApiProvider(api_key=sp_api_key)

    # 2. Fetch Football-Data.org roster
    fd_teams: list[ProviderTeam] = []
    if fd_provider:
        try:
            fd_teams = fd_provider.get_league_teams(fd_code)
        except Exception as e:
            logger.warning("Football-Data.org fetch failed for %s: %s", fd_code, e)

    # 3. Fetch SportAPI.ai roster (via /standings/{league_id})
    sp_teams: list[ProviderTeam] = []
    if sportapi_provider:
        try:
            sp_teams = sportapi_provider.get_league_teams(sportapi_league_id)
        except Exception as e:
            logger.warning("SportAPI standings fetch failed for %s: %s", sportapi_league_id, e)

    # If neither returned teams, use mock provider for offline development
    if not fd_teams and not sp_teams:
        mock = get_football_provider(user=user)
        fd_teams = mock.get_league_teams(fd_code)

    # 4. Dynamic Linking Engine
    # Map SportAPI teams by normalized slug for fast lookup
    sp_slug_map: dict[str, ProviderTeam] = {}
    for st in sp_teams:
        st_slug = normalize_slug(st.name)
        sp_slug_map[st_slug] = st
        if st.short_name:
            sp_slug_map[normalize_slug(st.short_name)] = st

    bridged: list[ProviderTeam] = []

    # If we have Football-Data teams, use them as base and bridge to SportAPI
    if fd_teams:
        for ft in fd_teams:
            ft_slug = normalize_slug(ft.name)
            matched_sp: ProviderTeam | None = None

            # A. Exact slug match
            if ft_slug in sp_slug_map:
                matched_sp = sp_slug_map[ft_slug]
            else:
                # B. Substring match
                for s_slug, s_team in sp_slug_map.items():
                    if s_slug in ft_slug or ft_slug in s_slug:
                        matched_sp = s_team
                        break

            # C. Check canonical dictionary
            if not matched_sp:
                canonical_slug = KNOWN_SPORTAPI_SLUGS.get(ft_slug) or KNOWN_SPORTAPI_SLUGS.get(normalize_slug(ft.short_name or ""))
                if canonical_slug:
                    for s_slug, s_team in sp_slug_map.items():
                        if s_slug == canonical_slug:
                            matched_sp = s_team
                            break

            sportapi_id = matched_sp.id if matched_sp else None
            badge = ft.badge_url or (matched_sp.badge_url if matched_sp else None)

            bridged.append(
                ProviderTeam(
                    id=ft.id,
                    name=ft.name,
                    short_name=ft.short_name or ft.name,
                    country=ft.country or country_name,
                    league_id=cfg["code"],
                    league_name=comp_name,
                    badge_url=badge,
                    fd_team_id=ft.id,
                    sportapi_team_id=sportapi_id,
                )
            )
    elif sp_teams:
        # Fallback to SportAPI roster if Football-Data is offline
        for st in sp_teams:
            bridged.append(
                ProviderTeam(
                    id=st.id,
                    name=st.name,
                    short_name=st.short_name or st.name,
                    country=st.country or country_name,
                    league_id=cfg["code"],
                    league_name=comp_name,
                    badge_url=st.badge_url,
                    fd_team_id=st.id,
                    sportapi_team_id=st.id,
                )
            )

    # Cache for 24h
    _BRIDGED_LEAGUE_CACHE[cache_key] = bridged
    _BRIDGED_LEAGUE_CACHE[cfg["id"]] = bridged
    _BRIDGED_LEAGUE_CACHE[cfg["fd_code"]] = bridged
    _BRIDGED_LEAGUE_CACHE[cfg["sportapi_id"]] = bridged
    return bridged
