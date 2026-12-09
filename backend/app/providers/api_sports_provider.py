"""Provider adapter for API-Sports / API-Football / SportAPI.

Provides real Championship fixtures, live match events, official lineups,
and authentic match statistics (possession, shots, corners, pass accuracy).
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

logger = logging.getLogger("clubpost.api_sports")


class ApiSportsProvider(FootballDataProvider):
    """Integration for API-Sports (api-football.com / RapidAPI)."""

    def __init__(self, api_key: str, is_rapidapi: bool = False):
        self.api_key = api_key.strip()
        self.is_rapidapi = is_rapidapi
        if is_rapidapi:
            self.base_url = "https://api-football-v1.p.rapidapi.com/v3"
            self._headers = {
                "x-rapidapi-key": self.api_key,
                "x-rapidapi-host": "api-football-v1.p.rapidapi.com",
            }
        else:
            self.base_url = "https://v3.football.api-sports.io"
            self._headers = {"x-apisports-key": self.api_key}

    @property
    def provider_name(self) -> str:
        return "api-sports"

    def _get(self, endpoint: str, params: dict | None = None) -> dict | None:
        """Execute GET request with timeout and error handling."""
        url = f"{self.base_url}{endpoint}"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, headers=self._headers, params=params)
                if resp.status_code == 200:
                    return resp.json()
                logger.warning("API-Sports error %s for %s: %s", resp.status_code, endpoint, resp.text[:200])
                return None
        except Exception as exc:
            logger.error("API-Sports connection failed for %s: %s", endpoint, exc)
            return None

    def get_leagues(self) -> list[ProviderLeague]:
        """Fetch popular leagues with API-Sports IDs."""
        return [
            ProviderLeague(
                id=l["apisports_id"],
                name=l["name"],
                country=l["country"],
                slug=l["id"],
                flag=l.get("flag"),
            )
            for l in DEFAULT_POPULAR_LEAGUES
        ]

    def get_league_teams(self, league_id: str) -> list[ProviderTeam]:
        """Fetch all official teams in a league from API-Sports."""
        target_id = league_id
        for l in DEFAULT_POPULAR_LEAGUES:
            if l["id"] == league_id or l["apisports_id"] == league_id:
                target_id = l["apisports_id"]
                break

        data = self._get("/teams", params={"league": target_id, "season": 2024})
        if not data or not data.get("response"):
            return []

        results: list[ProviderTeam] = []
        for item in data["response"]:
            t = item.get("team", {})
            results.append(
                ProviderTeam(
                    id=str(t.get("id")),
                    name=t.get("name", "Unknown"),
                    short_name=t.get("code") or t.get("name"),
                    country=item.get("country", {}).get("name") if isinstance(item.get("country"), dict) else str(item.get("country", "")),
                    badge_url=t.get("logo"),
                )
            )
        return results

    def search_teams(self, query: str) -> list[ProviderTeam]:
        """Search teams on API-Sports by keyword."""
        q = query.strip()
        if not q:
            return []

        data = self._get("/teams", params={"search": q})
        if not data or not data.get("response"):
            return []

        results: list[ProviderTeam] = []
        for item in data["response"]:
            t = item.get("team", {})
            results.append(
                ProviderTeam(
                    id=str(t.get("id")),
                    name=t.get("name", "Unknown"),
                    short_name=t.get("code") or t.get("name"),
                    country=item.get("country", {}).get("name") if isinstance(item.get("country"), dict) else str(item.get("country", "")),
                    badge_url=t.get("logo"),
                )
            )
        return results

    def get_team(self, team_id: str) -> ProviderTeam | None:
        """Fetch details for a specific team ID."""
        data = self._get("/teams", params={"id": team_id})
        if not data or not data.get("response"):
            return None

        item = data["response"][0]
        t = item.get("team", {})
        return ProviderTeam(
            id=str(t.get("id")),
            name=t.get("name", "Unknown"),
            short_name=t.get("code") or t.get("name"),
            country=item.get("country", {}).get("name") if isinstance(item.get("country"), dict) else str(item.get("country", "")),
            badge_url=t.get("logo"),
        )

    def _parse_fixture(self, item: dict[str, Any]) -> ProviderMatch:
        """Convert an API-Sports fixture object into a ProviderMatch model."""
        fixture = item.get("fixture", {})
        teams = item.get("teams", {})
        goals = item.get("goals", {})
        league = item.get("league", {})

        home_t = teams.get("home", {})
        away_t = teams.get("away", {})

        # Status normalization
        short_status = fixture.get("status", {}).get("short", "NS")
        status_map = {
            "NS": "scheduled",
            "TBD": "scheduled",
            "1H": "live",
            "2H": "live",
            "HT": "halftime",
            "ET": "live",
            "P": "live",
            "FT": "finished",
            "AET": "finished",
            "PEN": "finished",
            "PST": "postponed",
            "CANC": "cancelled",
        }
        status = status_map.get(short_status, "scheduled")

        # Kickoff time
        date_str = fixture.get("date")
        if date_str:
            try:
                ko = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            except Exception:
                ko = datetime.now(timezone.utc)
        else:
            ko = datetime.now(timezone.utc)

        minute = fixture.get("status", {}).get("elapsed")
        if minute is None and status == "halftime":
            minute = 45
        elif minute is None and status == "finished":
            minute = 90

        return ProviderMatch(
            id=str(fixture.get("id")),
            home_team_id=str(home_t.get("id", "")),
            home_team_name=home_t.get("name", "Home Team"),
            away_team_id=str(away_t.get("id", "")),
            away_team_name=away_t.get("name", "Away Team"),
            kickoff_time=ko,
            status=status,
            league_name=league.get("name"),
            venue=fixture.get("venue", {}).get("name"),
            home_score=goals.get("home"),
            away_score=goals.get("away"),
            minute=minute,
            raw_data=item,
        )

    def get_team_fixtures(self, team_id: str) -> list[ProviderMatch]:
        """Fetch next 3 scheduled fixtures for the team."""
        data = self._get("/fixtures", params={"team": team_id, "next": 3})
        if not data or not data.get("response"):
            return []
        return [self._parse_fixture(item) for item in data["response"][:3]]

    def get_team_recent_results(self, team_id: str) -> list[ProviderMatch]:
        """Fetch last 3 finished results with key events."""
        data = self._get("/fixtures", params={"team": team_id, "last": 3})
        if not data or not data.get("response"):
            return []

        results: list[ProviderMatch] = []
        for item in data["response"][:3]:
            m = self._parse_fixture(item)
            m.events = self.get_match_events(m.id)
            results.append(m)
        return results

    def get_live_match_for_team(self, team_id: str) -> ProviderMatch | None:
        """Fetch current active live match for the team."""
        data = self._get("/fixtures", params={"team": team_id, "live": "all"})
        if not data or not data.get("response"):
            return None

        m = self._parse_fixture(data["response"][0])
        m.events = self.get_match_events(m.id)
        return m

    def get_match_events(self, match_id: str) -> list[ProviderMatchEvent]:
        """Fetch all match events (goals, cards, substitutions) for fixture."""
        data = self._get("/fixtures/events", params={"fixture": match_id})
        if not data or not data.get("response"):
            return []

        events: list[ProviderMatchEvent] = []
        for idx, evt in enumerate(data["response"]):
            e_type = evt.get("type", "").lower()
            minute = evt.get("time", {}).get("elapsed", 0)
            team_name = evt.get("team", {}).get("name", "")
            player_name = evt.get("player", {}).get("name")
            assist_name = evt.get("assist", {}).get("name")
            detail = evt.get("detail", "")

            norm_type = "goal"
            if "goal" in e_type:
                norm_type = "goal"
                if assist_name:
                    detail = f"Assisted by {assist_name}."
            elif "card" in e_type:
                norm_type = "red_card" if "red" in detail.lower() else "yellow_card"
            elif "subst" in e_type:
                norm_type = "substitution"
                player_name = f"{assist_name} (IN) - {player_name} (OUT)"
                detail = f"Tactical substitution: {assist_name} replaces {evt.get('player', {}).get('name')}."

            events.append(
                ProviderMatchEvent(
                    id=f"{match_id}-evt-{idx+1}",
                    event_type=norm_type,
                    minute=minute,
                    player_name=player_name,
                    team_name=team_name,
                    event_detail=detail,
                )
            )

        events.sort(key=lambda e: e.minute)
        return events

    def get_match_lineup(self, match_id: str, home_team: str, away_team: str) -> dict | None:
        """Fetch real official lineup from API-Sports for both teams."""
        data = self._get("/fixtures/lineups", params={"fixture": match_id})
        if not data or not data.get("response") or len(data["response"]) < 2:
            return None

        home_data = data["response"][0]
        away_data = data["response"][1]

        home_xi = [
            {
                "number": p.get("player", {}).get("number", i + 1),
                "name": p.get("player", {}).get("name", "Player"),
                "pos": p.get("player", {}).get("pos", "M"),
            }
            for i, p in enumerate(home_data.get("startXI", []))
        ]
        home_bench = [
            f"#{p.get('player', {}).get('number', '')} {p.get('player', {}).get('name', 'Sub')}"
            for p in home_data.get("substitutes", [])
        ]

        away_xi = [
            {
                "number": p.get("player", {}).get("number", i + 1),
                "name": p.get("player", {}).get("name", "Player"),
                "pos": p.get("player", {}).get("pos", "M"),
            }
            for i, p in enumerate(away_data.get("startXI", []))
        ]
        away_bench = [
            f"#{p.get('player', {}).get('number', '')} {p.get('player', {}).get('name', 'Sub')}"
            for p in away_data.get("substitutes", [])
        ]

        h_manager = home_data.get("coach", {}).get("name", "Head Coach")
        a_manager = away_data.get("coach", {}).get("name", "Head Coach")

        return {
            "home_formation": home_data.get("formation", "4-3-3"),
            "away_formation": away_data.get("formation", "4-2-3-1"),
            "is_confirmed": True,
            "lineup_status": "confirmed",
            "status_badge": "Official Confirmed Starting XI",
            "release_note": "Official team sheet published by match officials.",
            "home_starting_xi": home_xi,
            "home_bench": home_bench,
            "home_team_news": {
                "starting_changes": [f"{h_manager} confirms official matchday lineup."],
                "missing_players": [],
                "tactical_notes": f"Lining up in {home_data.get('formation', '4-3-3')} under {h_manager}.",
            },
            "away_starting_xi": away_xi,
            "away_bench": away_bench,
            "away_team_news": {
                "starting_changes": [f"{a_manager} names starting XI."],
                "missing_players": [],
                "tactical_notes": f"Lining up in {away_data.get('formation', '4-2-3-1')} under {a_manager}.",
            },
        }

    def get_match_statistics(self, match_id: str) -> dict[str, str]:
        """Fetch authentic possession, shots, and passes from API-Sports."""
        data = self._get("/fixtures/statistics", params={"fixture": match_id})
        if not data or not data.get("response") or len(data["response"]) < 2:
            return {}

        def extract_stat(team_stats: list[dict], name: str, default: str = "0") -> str:
            for s in team_stats:
                if s.get("type", "").lower() == name.lower():
                    val = s.get("value")
                    return str(val) if val is not None else default
            return default

        h_stats = data["response"][0].get("statistics", [])
        a_stats = data["response"][1].get("statistics", [])

        h_pos = extract_stat(h_stats, "Ball Possession", "50%")
        a_pos = extract_stat(a_stats, "Ball Possession", "50%")

        h_shots = extract_stat(h_stats, "Total Shots", "0")
        h_ontarget = extract_stat(h_stats, "Shots on Goal", "0")
        a_shots = extract_stat(a_stats, "Total Shots", "0")
        a_ontarget = extract_stat(a_stats, "Shots on Goal", "0")

        h_corners = extract_stat(h_stats, "Corner Kicks", "0")
        a_corners = extract_stat(a_stats, "Corner Kicks", "0")

        h_fouls = extract_stat(h_stats, "Fouls", "0")
        a_fouls = extract_stat(a_stats, "Fouls", "0")

        return {
            "possession": f"{h_pos} - {a_pos}",
            "shots": f"{h_shots} ({h_ontarget} on target) - {a_shots} ({a_ontarget} on target)",
            "corners": f"{h_corners} - {a_corners}",
            "fouls": f"{h_fouls} - {a_fouls}",
        }

    def test_connection(self) -> dict[str, Any]:
        """Test API-Sports credentials and quota status."""
        try:
            data = self._get("/status")
            if data and data.get("response"):
                resp_data = data["response"]
                subscription = resp_data.get("subscription", {})
                requests = resp_data.get("requests", {})
                plan_name = subscription.get("plan", "Active")
                used = requests.get("current", 0)
                limit = requests.get("limit_day", 100)
                return {
                    "status": "ok",
                    "provider": "api-sports",
                    "plan": plan_name,
                    "requests_used": used,
                    "requests_limit": limit,
                    "message": f"Successfully connected to API-Sports ({plan_name} plan, {used}/{limit} calls used today).",
                }

            # Fallback team check if /status endpoint has different structure
            teams = self.search_teams("Southampton")
            if teams:
                return {
                    "status": "ok",
                    "provider": "api-sports",
                    "message": "Successfully connected to API-Sports football database.",
                }

            return {
                "status": "error",
                "provider": "api-sports",
                "message": "Could not verify API-Sports key. Please ensure your API key is correct.",
            }
        except Exception as exc:
            return {
                "status": "error",
                "provider": "api-sports",
                "message": f"Connection to API-Sports failed: {str(exc)}",
            }

