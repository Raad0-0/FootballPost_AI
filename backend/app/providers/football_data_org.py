"""Football Data Provider for football-data.org v4 API.

Provides real live scores, real fixtures, real match events, and real lineups
for Premier League, Champions League, La Liga, Serie A, Bundesliga, etc.
"""

from datetime import datetime, timezone
import logging
from typing import Any
import httpx

from app.providers.base import (
    DEFAULT_POPULAR_LEAGUES,
    FootballDataProvider,
    ProviderLeague,
    ProviderMatch,
    ProviderMatchEvent,
    ProviderTeam,
)

logger = logging.getLogger(__name__)


# Built-in directory of popular European clubs with their official football-data.org IDs
POPULAR_TEAMS: list[dict[str, Any]] = [
    {"id": "57", "name": "Arsenal FC", "short_name": "Arsenal", "country": "England", "league_id": "PL", "league_name": "Premier League", "badge_url": "https://crests.football-data.org/57.png"},
    {"id": "65", "name": "Manchester City FC", "short_name": "Man City", "country": "England", "league_id": "PL", "league_name": "Premier League", "badge_url": "https://crests.football-data.org/65.png"},
    {"id": "64", "name": "Liverpool FC", "short_name": "Liverpool", "country": "England", "league_id": "PL", "league_name": "Premier League", "badge_url": "https://crests.football-data.org/64.png"},
    {"id": "61", "name": "Chelsea FC", "short_name": "Chelsea", "country": "England", "league_id": "PL", "league_name": "Premier League", "badge_url": "https://crests.football-data.org/61.png"},
    {"id": "66", "name": "Manchester United FC", "short_name": "Man United", "country": "England", "league_id": "PL", "league_name": "Premier League", "badge_url": "https://crests.football-data.org/66.png"},
    {"id": "73", "name": "Tottenham Hotspur FC", "short_name": "Tottenham", "country": "England", "league_id": "PL", "league_name": "Premier League", "badge_url": "https://crests.football-data.org/73.png"},
    {"id": "81", "name": "FC Barcelona", "short_name": "Barcelona", "country": "Spain", "league_id": "PD", "league_name": "La Liga", "badge_url": "https://crests.football-data.org/81.png"},
    {"id": "86", "name": "Real Madrid CF", "short_name": "Real Madrid", "country": "Spain", "league_id": "PD", "league_name": "La Liga", "badge_url": "https://crests.football-data.org/86.png"},
    {"id": "78", "name": "Club Atlético de Madrid", "short_name": "Atlético", "country": "Spain", "league_id": "PD", "league_name": "La Liga", "badge_url": "https://crests.football-data.org/78.png"},
    {"id": "5", "name": "FC Bayern München", "short_name": "Bayern", "country": "Germany", "league_id": "BL1", "league_name": "Bundesliga", "badge_url": "https://crests.football-data.org/5.png"},
    {"id": "4", "name": "Borussia Dortmund", "short_name": "Dortmund", "country": "Germany", "league_id": "BL1", "league_name": "Bundesliga", "badge_url": "https://crests.football-data.org/4.png"},
    {"id": "524", "name": "Paris Saint-Germain FC", "short_name": "PSG", "country": "France", "league_id": "FL1", "league_name": "Ligue 1", "badge_url": "https://crests.football-data.org/524.png"},
    {"id": "108", "name": "FC Internazionale Milano", "short_name": "Inter", "country": "Italy", "league_id": "SA", "league_name": "Serie A", "badge_url": "https://crests.football-data.org/108.png"},
    {"id": "98", "name": "AC Milan", "short_name": "Milan", "country": "Italy", "league_id": "SA", "league_name": "Serie A", "badge_url": "https://crests.football-data.org/98.png"},
    {"id": "109", "name": "Juventus FC", "short_name": "Juventus", "country": "Italy", "league_id": "SA", "league_name": "Serie A", "badge_url": "https://crests.football-data.org/109.png"},
]


class FootballDataOrgProvider(FootballDataProvider):
    """Real live football data integration via football-data.org API v4."""

    def __init__(self, api_key: str):
        self.api_key = api_key.strip()
        self.base_url = "https://api.football-data.org/v4"
        self._headers = {"X-Auth-Token": self.api_key}
        self._cached_league_teams: dict[str, list[ProviderTeam]] = {}
        self._cached_teams: dict[str, ProviderTeam] = {}

    @property
    def provider_name(self) -> str:
        return "football-data.org"

    def get_leagues(self) -> list[ProviderLeague]:
        """Return supported leagues for football-data.org."""
        return [
            ProviderLeague(
                id=l.get("fd_code", l["id"]),
                name=l["name"],
                country=l["country"],
                slug=l["id"],
                flag=l.get("flag"),
            )
            for l in DEFAULT_POPULAR_LEAGUES
            if l.get("fd_code")
        ]

    def get_league_teams(self, league_id: str) -> list[ProviderTeam]:
        """Fetch all official teams belonging to a competition via football-data.org v4."""
        if league_id in self._cached_league_teams:
            return self._cached_league_teams[league_id]

        target_code = league_id
        comp_name = "League"
        comp_country = "Europe"
        for l in DEFAULT_POPULAR_LEAGUES:
            if l["id"] == league_id or l.get("fd_code") == league_id:
                target_code = l.get("fd_code", league_id)
                comp_name = l["name"]
                comp_country = l["country"]
                break

        data = self._get(f"/competitions/{target_code}/teams")
        if not data or not data.get("teams"):
            return []

        comp_meta = data.get("competition", {})
        c_name = comp_meta.get("name") or comp_name
        teams: list[ProviderTeam] = []
        for t in data["teams"]:
            tid = str(t.get("id"))
            p_team = ProviderTeam(
                id=tid,
                name=t.get("name", "Unknown"),
                short_name=t.get("shortName") or t.get("tla") or t.get("name"),
                country=t.get("area", {}).get("name") or comp_country,
                league_id=target_code,
                league_name=c_name,
                badge_url=t.get("crest"),
            )
            teams.append(p_team)
            self._cached_teams[tid] = p_team

        self._cached_league_teams[league_id] = teams
        self._cached_league_teams[target_code] = teams
        return teams

    def _get(self, endpoint: str, params: dict | None = None) -> dict | None:
        """Make an authenticated GET request to football-data.org with rate limit tracking."""
        from app.services.quota_service import record_football_data_request

        url = f"{self.base_url}{endpoint}"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, headers=self._headers, params=params)

                # Capture rate limit headers from football-data.org
                avail = resp.headers.get("X-Requests-Available-Minute")
                reset = resp.headers.get("X-RequestCounter-Reset")
                record_football_data_request(
                    endpoint=endpoint,
                    status_code=resp.status_code,
                    available_minute=int(avail) if avail and avail.isdigit() else None,
                    reset_seconds=int(reset) if reset and reset.isdigit() else None,
                )

                if resp.status_code == 200:
                    return resp.json()
                logger.warning(
                    "football-data.org error %s for %s: %s (Available this min: %s)",
                    resp.status_code,
                    endpoint,
                    resp.text[:200],
                    avail or "N/A",
                )
                return None
        except Exception as exc:
            logger.error("Failed to connect to football-data.org %s: %s", endpoint, exc)
            return None

    def search_teams(self, query: str) -> list[ProviderTeam]:
        """Search clubs matching query against comprehensive database, live API, or dynamic registry."""
        from app.services.team_intelligence import CLUB_ROSTERS

        q = query.strip().lower()
        matched: dict[str, ProviderTeam] = {}

        # 1. Match against built-in popular teams
        for item in POPULAR_TEAMS:
            if (
                q in item["name"].lower()
                or (item["short_name"] and q in item["short_name"].lower())
                or (item["country"] and q in item["country"].lower())
            ):
                matched[item["name"]] = ProviderTeam(
                    id=str(item["id"]),
                    name=item["name"],
                    short_name=item["short_name"],
                    country=item["country"],
                    league_id=item["league_id"],
                    league_name=item["league_name"],
                    badge_url=item["badge_url"],
                )

        # 2. Match against full roster database
        for slug, c in CLUB_ROSTERS.items():
            if (
                q in slug
                or q in c["name"].lower()
                or (c.get("short_name") and q in c["short_name"].lower())
                or (c.get("country") and q in c["country"].lower())
            ):
                matched[c["name"]] = ProviderTeam(
                    id=str(c.get("id", slug)),
                    name=c["name"],
                    short_name=c.get("short_name", c["name"]),
                    country=c.get("country", "Europe"),
                    league_id=c.get("league", "League")[:3].upper(),
                    league_name=c.get("league", "League"),
                    badge_url=c.get("badge_url"),
                )

        # 3. Check cached league teams
        for league_teams in self._cached_league_teams.values():
            for t in league_teams:
                if (
                    q in t.name.lower()
                    or (t.short_name and q in t.short_name.lower())
                    or (t.country and q in t.country.lower())
                ):
                    matched[t.name] = t

        if matched:
            return list(matched.values())

        # 4. If online, attempt live API query
        data = self._get("/teams", params={"limit": 50})
        if data and "teams" in data:
            for t in data["teams"]:
                t_name = t.get("name", "")
                s_name = t.get("shortName", "")
                if q in t_name.lower() or (s_name and q in s_name.lower()):
                    matched[t_name] = ProviderTeam(
                        id=str(t.get("id")),
                        name=t_name,
                        short_name=s_name,
                        country=t.get("area", {}).get("name"),
                        badge_url=t.get("crest"),
                    )

        if matched:
            return list(matched.values())

        # No synthetic fallback (no made up clubs or misinformation)
        return []


    def get_team(self, team_id: str) -> ProviderTeam | None:
        """Fetch details of a specific team by provider ID."""
        # Check built-in cache first
        for item in POPULAR_TEAMS:
            if str(item["id"]) == str(team_id):
                return ProviderTeam(
                    id=str(item["id"]),
                    name=item["name"],
                    short_name=item["short_name"],
                    country=item["country"],
                    league_id=item["league_id"],
                    league_name=item["league_name"],
                    badge_url=item["badge_url"],
                )

        data = self._get(f"/teams/{team_id}")
        if not data:
            return None

        return ProviderTeam(
            id=str(data.get("id")),
            name=data.get("name", "Unknown Team"),
            short_name=data.get("shortName"),
            country=data.get("area", {}).get("name"),
            badge_url=data.get("crest"),
        )

    def _parse_match(self, m: dict[str, Any]) -> ProviderMatch:
        """Parse a football-data.org match payload into a ProviderMatch model."""
        match_id = str(m.get("id"))
        home = m.get("homeTeam", {})
        away = m.get("awayTeam", {})
        score = m.get("score", {})
        ft_score = score.get("fullTime", {})
        ht_score = score.get("halfTime", {})

        api_status = m.get("status", "SCHEDULED")
        status_map = {
            "SCHEDULED": "scheduled",
            "TIMED": "scheduled",
            "IN_PLAY": "live",
            "PAUSED": "halftime",
            "FINISHED": "finished",
            "POSTPONED": "postponed",
            "CANCELLED": "cancelled",
        }
        status = status_map.get(api_status, "scheduled")

        # Parse Kickoff time
        utc_str = m.get("utcDate")
        if utc_str:
            try:
                ko = datetime.fromisoformat(utc_str.replace("Z", "+00:00"))
            except Exception:
                ko = datetime.now(timezone.utc)
        else:
            ko = datetime.now(timezone.utc)

        # Minute calculation: football-data.org returns status; if IN_PLAY, estimate minute from kickoff
        minute = m.get("minute")
        if minute is None and status == "live":
            elapsed = int((datetime.now(timezone.utc) - ko).total_seconds() / 60)
            minute = max(1, min(elapsed, 95))
        elif status == "halftime":
            minute = 45
        elif status == "finished":
            minute = 90

        home_score = ft_score.get("home") if ft_score.get("home") is not None else ht_score.get("home")
        away_score = ft_score.get("away") if ft_score.get("away") is not None else ht_score.get("away")

        return ProviderMatch(
            id=match_id,
            home_team_id=str(home.get("id", "")),
            home_team_name=home.get("name", "Home Team"),
            away_team_id=str(away.get("id", "")),
            away_team_name=away.get("name", "Away Team"),
            kickoff_time=ko,
            status=status,
            league_name=m.get("competition", {}).get("name"),
            venue=m.get("venue"),
            home_score=home_score,
            away_score=away_score,
            minute=minute,
            raw_data=m,
        )

    def get_team_fixtures(self, team_id: str) -> list[ProviderMatch]:
        """Fetch next 3 upcoming scheduled fixtures for a given team."""
        data = self._get(f"/teams/{team_id}/matches", params={"status": "SCHEDULED", "limit": 3})
        if not data or "matches" not in data:
            return []

        matches: list[ProviderMatch] = []
        for m in data.get("matches", []):
            matches.append(self._parse_match(m))
        return matches[:3]

    def get_team_recent_results(self, team_id: str) -> list[ProviderMatch]:
        """Fetch last 3 finished match results for a given team, including their key moments."""
        data = self._get(f"/teams/{team_id}/matches", params={"status": "FINISHED", "limit": 3})
        if not data or "matches" not in data:
            return []

        # Sort descending by date
        sorted_matches = sorted(data.get("matches", []), key=lambda x: x.get("utcDate", ""), reverse=True)
        results: list[ProviderMatch] = []
        for m in sorted_matches[:3]:
            parsed = self._parse_match(m)
            # CRITICAL: Always attach the real events (goals, cards, subs) for every finished match!
            parsed.events = self.get_match_events(parsed.id)
            results.append(parsed)
        return results

    def get_live_match_for_team(self, team_id: str) -> ProviderMatch | None:
        """Fetch current live match for a given team if one is in progress."""
        data = self._get(f"/teams/{team_id}/matches", params={"status": "IN_PLAY,PAUSED"})
        if not data or not data.get("matches"):
            # Check all live matches across the provider
            all_live = self._get("/matches", params={"status": "IN_PLAY,PAUSED"})
            if all_live and all_live.get("matches"):
                for m in all_live["matches"]:
                    h_id = str(m.get("homeTeam", {}).get("id"))
                    a_id = str(m.get("awayTeam", {}).get("id"))
                    if h_id == str(team_id) or a_id == str(team_id):
                        match_obj = self._parse_match(m)
                        match_obj.events = self.get_match_events(match_obj.id)
                        return match_obj
            return None

        m = data["matches"][0]
        match_obj = self._parse_match(m)
        match_obj.events = self.get_match_events(match_obj.id)
        return match_obj

    def get_match_events(self, match_id: str) -> list[ProviderMatchEvent]:
        """Fetch all goals, cards, substitutions, and timeline events for a match."""
        data = self._get(f"/matches/{match_id}")
        if not data:
            return []

        events: list[ProviderMatchEvent] = []

        # 1. Parse Goals
        goals = data.get("goals") or []
        for i, g in enumerate(goals):
            scorer = g.get("scorer", {}).get("name") or "Player"
            team = g.get("team", {}).get("name")
            min_val = g.get("minute", 0)
            assist = g.get("assist", {}).get("name")
            detail = f"Assisted by {assist}" if assist else "Goal scored"
            events.append(
                ProviderMatchEvent(
                    id=f"{match_id}-goal-{i+1}",
                    event_type="goal",
                    minute=min_val,
                    player_name=scorer,
                    team_name=team,
                    event_detail=detail,
                )
            )

        # 2. Parse Bookings / Cards
        bookings = data.get("bookings") or []
        for i, b in enumerate(bookings):
            player = b.get("player", {}).get("name") or "Player"
            team = b.get("team", {}).get("name")
            min_val = b.get("minute", 0)
            card = b.get("card", "YELLOW_CARD")
            evt_type = "red_card" if "RED" in card else "yellow_card"
            events.append(
                ProviderMatchEvent(
                    id=f"{match_id}-card-{i+1}",
                    event_type=evt_type,
                    minute=min_val,
                    player_name=player,
                    team_name=team,
                    event_detail=f"{evt_type.replace('_', ' ').title()} issued.",
                )
            )

        # 3. Parse Substitutions
        subs = data.get("substitutions") or []
        for i, s in enumerate(subs):
            min_val = s.get("minute", 0)
            team = s.get("team", {}).get("name")
            p_in = s.get("playerIn", {}).get("name") or "Sub In"
            p_out = s.get("playerOut", {}).get("name") or "Sub Out"
            events.append(
                ProviderMatchEvent(
                    id=f"{match_id}-sub-{i+1}",
                    event_type="substitution",
                    minute=min_val,
                    player_name=f"{p_in} (IN) - {p_out} (OUT)",
                    team_name=team,
                    event_detail=f"Tactical substitution: {p_in} replaces {p_out}.",
                )
            )

        # Sort chronologically by minute
        events.sort(key=lambda e: e.minute)
        return events

    def test_connection(self) -> dict[str, Any]:
        """Test football-data.org API token."""
        try:
            data = self._get("/competitions")
            if data and "competitions" in data:
                count = len(data["competitions"])
                return {
                    "status": "ok",
                    "provider": "football-data.org",
                    "message": f"Successfully connected to Football-Data.org ({count} competitions available).",
                }
            return {
                "status": "error",
                "provider": "football-data.org",
                "message": "Invalid API token for football-data.org.",
            }
        except Exception as exc:
            return {
                "status": "error",
                "provider": "football-data.org",
                "message": f"Connection to football-data.org failed: {str(exc)}",
            }

