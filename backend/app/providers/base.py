"""Abstract Base Class and data models for Football Data Providers."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any


def normalize_team_name(name: str | None) -> str:
    """Normalize club/team name for resilient cross-provider matching.

    Removes common suffixes (FC, AFC, CF, SC, Club, etc.) and punctuation.
    """
    if not name:
        return ""
    text = name.lower()
    text = re.sub(r"\b(fc|afc|cf|sc|club|the|athletic)\b", "", text)
    return re.sub(r"[^a-z0-9]", "", text).strip()


def is_matching_fixture(
    home1: str | None,
    away1: str | None,
    date1: Any,
    home2: str | None,
    away2: str | None,
    date2: Any,
    max_hour_delta: float = 36.0,
) -> bool:
    """Check if two fixtures represent the exact same match across different data providers.

    Compares normalized team names and verifies kickoff date proximity (within max_hour_delta).
    """
    nh1, na1 = normalize_team_name(home1), normalize_team_name(away1)
    nh2, na2 = normalize_team_name(home2), normalize_team_name(away2)

    direct_match = (
        bool(nh1 and nh2 and (nh1 in nh2 or nh2 in nh1))
        and bool(na1 and na2 and (na1 in na2 or na2 in na1))
    )
    reversed_match = (
        bool(nh1 and na2 and (nh1 in na2 or na2 in nh1))
        and bool(na1 and nh2 and (na1 in nh2 or nh2 in na1))
    )

    if not (direct_match or reversed_match):
        return False

    if date1 and date2:
        try:
            d1_str = str(date1)[:19].replace("T", " ")
            d2_str = str(date2)[:19].replace("T", " ")
            dt1 = datetime.fromisoformat(d1_str)
            dt2 = datetime.fromisoformat(d2_str)
            if abs((dt1 - dt2).total_seconds()) > max_hour_delta * 3600:
                return False
        except Exception:
            s1 = str(date1)[:10]
            s2 = str(date2)[:10]
            if s1 and s2 and len(s1) == 10 and len(s2) == 10 and s1 != s2:
                return False

    return True


@dataclass
class ProviderTeam:
    """Represents a football team returned by a data provider."""

    id: str
    name: str
    short_name: str | None = None
    country: str | None = None
    league_id: str | None = None
    league_name: str | None = None
    badge_url: str | None = None
    fd_team_id: str | None = None
    sportapi_team_id: str | None = None


@dataclass
class ProviderLeague:
    """Represents a football league or competition."""

    id: str
    name: str
    country: str | None = None
    country_badge: str | None = None
    slug: str | None = None
    flag: str | None = None
    badge_url: str | None = None
    fd_code: str | None = None
    sportapi_id: str | None = None


DEFAULT_POPULAR_LEAGUES = [
    {"id": "PL", "code": "PL", "sportapi_id": "24", "apisports_id": "39", "fd_code": "PL", "name": "Premier League", "country": "England", "country_badge": "ENG", "flag": "ENG"},
    {"id": "PD", "code": "PD", "sportapi_id": "1", "apisports_id": "140", "fd_code": "PD", "name": "La Liga", "country": "Spain", "country_badge": "ESP", "flag": "ESP"},
    {"id": "BL1", "code": "BL1", "sportapi_id": "2", "apisports_id": "78", "fd_code": "BL1", "name": "Bundesliga", "country": "Germany", "country_badge": "GER", "flag": "GER"},
    {"id": "SA", "code": "SA", "sportapi_id": "3", "apisports_id": "135", "fd_code": "SA", "name": "Serie A", "country": "Italy", "country_badge": "ITA", "flag": "ITA"},
    {"id": "FL1", "code": "FL1", "sportapi_id": "11", "apisports_id": "61", "fd_code": "FL1", "name": "Ligue 1", "country": "France", "country_badge": "FRA", "flag": "FRA"},
    {"id": "ELC", "code": "ELC", "sportapi_id": "53", "apisports_id": "40", "fd_code": "ELC", "name": "Championship", "country": "England", "country_badge": "ENG-2", "flag": "ENG-2"},
    {"id": "CL", "code": "CL", "sportapi_id": "18", "apisports_id": "2", "fd_code": "CL", "name": "UEFA Champions League", "country": "Europe", "country_badge": "EU", "flag": "EU"},
    {"id": "DED", "code": "DED", "sportapi_id": "8", "apisports_id": "88", "fd_code": "DED", "name": "Eredivisie", "country": "Netherlands", "country_badge": "NED", "flag": "NED"},
    {"id": "PPL", "code": "PPL", "sportapi_id": "9", "apisports_id": "94", "fd_code": "PPL", "name": "Primeira Liga", "country": "Portugal", "country_badge": "POR", "flag": "POR"},
    {"id": "BSA", "code": "BSA", "sportapi_id": "4", "apisports_id": "71", "fd_code": "BSA", "name": "Brasileirão Série A", "country": "Brazil", "country_badge": "BRA", "flag": "BRA"},
    {"id": "WC", "code": "WC", "sportapi_id": "10", "apisports_id": "1", "fd_code": "WC", "name": "FIFA World Cup", "country": "International", "country_badge": "FIFA", "flag": "FIFA"},
    {"id": "EC", "code": "EC", "sportapi_id": "15", "apisports_id": "4", "fd_code": "EC", "name": "European Championship", "country": "Europe", "country_badge": "EURO", "flag": "EURO"},
]


@dataclass
class ProviderMatchEvent:
    """Represents a key match event (goal, card, substitution, etc.)."""

    id: str
    event_type: str  # goal, penalty, red_card, yellow_card, substitution, halftime, fulltime
    minute: int
    player_name: str | None = None
    team_name: str | None = None
    event_detail: str | None = None  # e.g., "Assisted by Player B", "Second yellow"


@dataclass
class ProviderMatch:
    """Represents a football match returned by a data provider."""

    id: str
    home_team_id: str
    home_team_name: str
    away_team_id: str
    away_team_name: str
    kickoff_time: datetime
    status: str  # scheduled, live, halftime, finished, postponed, cancelled
    league_name: str | None = None
    venue: str | None = None
    home_score: int | None = None
    away_score: int | None = None
    minute: int | None = None
    events: list[ProviderMatchEvent] = field(default_factory=list)
    raw_data: dict[str, Any] = field(default_factory=dict)


class FootballDataProvider(ABC):
    """Abstract interface that all football data providers (Mock, API-Football, etc.) must implement."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider (e.g. 'mock', 'football-data', 'api-football')."""
        pass

    @abstractmethod
    def search_teams(self, query: str) -> list[ProviderTeam]:
        """Search for teams matching the query string."""
        pass

    @abstractmethod
    def get_team(self, team_id: str) -> ProviderTeam | None:
        """Fetch details of a specific team by provider team ID."""
        pass

    @abstractmethod
    def get_team_fixtures(self, team_id: str) -> list[ProviderMatch]:
        """Fetch upcoming scheduled fixtures for a given team."""
        pass

    @abstractmethod
    def get_team_recent_results(self, team_id: str) -> list[ProviderMatch]:
        """Fetch recent finished match results for a given team."""
        pass

    @abstractmethod
    def get_live_match_for_team(self, team_id: str) -> ProviderMatch | None:
        """Fetch current live match for a given team if one is in progress, else None."""
        pass

    @abstractmethod
    def get_match_events(self, match_id: str) -> list[ProviderMatchEvent]:
        """Fetch all events for a specific match."""
        pass

    def get_match(self, match_id: str) -> ProviderMatch | None:
        """Fetch detailed match by provider ID."""
        return None

    def get_leagues(self) -> list[ProviderLeague]:
        """Fetch available leagues or competitions for this provider."""
        return [
            ProviderLeague(
                id=l["id"],
                name=l["name"],
                country=l["country"],
                country_badge=l.get("country_badge") or l.get("flag", "SOC"),
                slug=l.get("code") or l["id"],
                flag=l.get("country_badge") or l.get("flag", "SOC"),
                fd_code=l.get("fd_code"),
                sportapi_id=l.get("sportapi_id"),
            )
            for l in DEFAULT_POPULAR_LEAGUES
        ]

    def get_league_teams(self, league_id: str) -> list[ProviderTeam]:
        """Fetch all official teams belonging to a specific league."""
        return []

    def test_connection(self) -> dict[str, Any]:
        """Verify API credentials and connectivity with the provider."""
        return {"status": "ok", "provider": self.provider_name, "message": f"{self.provider_name} ready"}

    def resolve_fixture_by_teams(
        self,
        home_team: str,
        away_team: str,
        match_date: Any = None,
        team_id: str | None = None,
        current_id: str | None = None,
    ) -> str | None:
        """Resolve a foreign or mismatched match ID to this provider's native match/fixture ID.

        Subclasses override this to search their bundle, cache, or API by teams & kickoff date.
        """
        return current_id


