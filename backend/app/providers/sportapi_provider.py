"""Provider adapter for SportAPI.ai (https://sportapi.ai/api).

Provides authentic fixtures, results, live match events, official lineups,
and match statistics directly from the modern SportAPI.ai platform.
"""

from datetime import datetime, timezone
import logging
import re
from typing import Any
import httpx

from app.providers.base import (
    DEFAULT_POPULAR_LEAGUES,
    FootballDataProvider,
    ProviderLeague,
    ProviderMatch,
    ProviderMatchEvent,
    ProviderTeam,
    is_matching_fixture,
    normalize_team_name,
)

logger = logging.getLogger("clubpost.sportapi")

# Shared module-level cache across provider instances
_GLOBAL_LEAGUE_CACHE: dict[str, list[ProviderTeam]] = {}
_GLOBAL_TEAM_CACHE: dict[str, dict[str, Any]] = {}

# Canonical mapping of common club queries/aliases to verified SportAPI.ai slugs
KNOWN_SPORTAPI_SLUGS: dict[str, str] = {
    "arsenal": "arsenal",
    "manchester city": "manchester-city",
    "man city": "manchester-city",
    "mancity": "manchester-city",
    "manchester united": "manchester-united",
    "man united": "manchester-united",
    "manutd": "manchester-united",
    "liverpool": "liverpool",
    "chelsea": "chelsea",
    "tottenham": "tottenham-hotspur",
    "tottenham hotspur": "tottenham-hotspur",
    "spurs": "tottenham-hotspur",
    "aston villa": "aston-villa",
    "newcastle": "newcastle-united",
    "newcastle united": "newcastle-united",
    "brighton": "brighton-and-hove-albion",
    "west ham": "west-ham-united",
    "everton": "everton",
    "southampton": "southampton",
    "barcelona": "barcelona",
    "fc barcelona": "barcelona",
    "barca": "barcelona",
    "real madrid": "real-madrid",
    "atletico madrid": "atletico-madrid",
    "athletic bilbao": "athletic-club",
    "real betis": "real-betis",
    "real sociedad": "real-sociedad",
    "sevilla": "sevilla",
    "villarreal": "villarreal",
    "girona": "girona",
    "bayern munich": "bayern-munchen",
    "bayern": "bayern-munchen",
    "borussia dortmund": "borussia-dortmund",
    "dortmund": "borussia-dortmund",
    "bayer leverkusen": "bayer-leverkusen",
    "leverkusen": "bayer-leverkusen",
    "rb leipzig": "rb-leipzig",
    "inter": "internazionale",
    "inter milan": "internazionale",
    "ac milan": "milan",
    "milan": "milan",
    "juventus": "juventus",
    "napoli": "napoli",
    "roma": "roma",
    "lazio": "lazio",
    "paris saint-germain": "paris-saint-germain",
    "psg": "paris-saint-germain",
    "marseille": "olympique-de-marseille",
    "monaco": "monaco",
    "ajax": "ajax",
    "psv": "psv",
    "inter miami": "inter-miami",
}


def _extract_injured_player_and_clean_sub(extra: str) -> tuple[str | None, str]:
    """Parse out the outgoing player forced off by injury and a clean substitution label."""
    text = str(extra or "").strip()
    if not text:
        return None, ""
    clean = text
    if clean.lower().startswith("off:"):
        clean = clean[4:].strip()
    for phrase in [
        "because of an injury",
        "because of injury",
        "(injury)",
        "injury",
        "injured",
    ]:
        clean = re.sub(re.escape(phrase), "", clean, flags=re.IGNORECASE)
    injured_name = clean.strip(" ()-:,. ")
    clean_sub = f"Off: {injured_name}" if injured_name else "Tactical change"
    return (injured_name if injured_name else None), clean_sub


class SportApiProvider(FootballDataProvider):
    """Direct integration for SportAPI.ai using X-Api-Key authentication."""

    def __init__(self, api_key: str):
        self.api_key = api_key.strip()
        self.base_url = "https://sportapi.ai/api"
        self._headers = {
            "X-Api-Key": self.api_key,
            "Accept": "application/json",
            "User-Agent": "ClubPost/1.0",
        }
        self._cached_teams = _GLOBAL_TEAM_CACHE
        self._cached_league_teams = _GLOBAL_LEAGUE_CACHE
        self._fixture_id_bridge: dict[str, str] = {}

    @property
    def provider_name(self) -> str:
        return "sportapi"

    def _get(self, endpoint: str, params: dict | None = None) -> tuple[dict | None, dict[str, str]]:
        """Execute GET request with timeout and rate limit header extraction."""
        url = f"{self.base_url}{endpoint}"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(url, headers=self._headers, params=params)
                headers_dict = dict(resp.headers)
                if resp.status_code == 200:
                    return resp.json(), headers_dict
                logger.warning("SportAPI.ai error %s for %s: %s", resp.status_code, endpoint, resp.text[:200])
                return None, headers_dict
        except Exception as exc:
            logger.error("SportAPI.ai connection failed for %s: %s", endpoint, exc)
            return None, {}

    def _to_slug(self, query: str) -> str:
        """Convert club name to a URL slug."""
        cleaned = query.lower().strip()
        for drop in ["fc ", "afc ", "cf ", " club", " fc", " afc", " cf"]:
            cleaned = cleaned.replace(drop, "")
        return cleaned.replace(" ", "-").strip("-")

    def get_leagues(self) -> list[ProviderLeague]:
        """Return available leagues with their verified SportAPI competition identifiers."""
        return [
            ProviderLeague(
                id=l["sportapi_id"],
                name=l["name"],
                country=l["country"],
                slug=l["id"],
                flag=l.get("flag"),
            )
            for l in DEFAULT_POPULAR_LEAGUES
        ]

    def get_league_teams(self, league_id: str) -> list[ProviderTeam]:
        """Fetch all official clubs belonging to a league via SportAPI.ai standings table."""
        # Check cache
        if league_id in self._cached_league_teams:
            return self._cached_league_teams[league_id]

        # Resolve league ID (support slug or numeric ID)
        target_id = league_id
        league_meta_country = "Europe"
        league_meta_name = "League"

        for l in DEFAULT_POPULAR_LEAGUES:
            if l["id"] == league_id or l["sportapi_id"] == league_id:
                target_id = l["sportapi_id"]
                league_meta_country = l["country"]
                league_meta_name = l["name"]
                break

        data, _ = self._get(f"/standings/{target_id}")
        if not data or not data.get("data"):
            # Fallback test with slug
            if not target_id.isdigit():
                data, _ = self._get(f"/standings/{self._to_slug(target_id)}")

        if not data or not data.get("data"):
            return []

        league_meta = data.get("league", {})
        country_name = league_meta.get("country") or league_meta.get("zone") or league_meta_country
        comp_name = league_meta.get("name") or league_meta_name

        teams: list[ProviderTeam] = []
        for row in data.get("data", []):
            t = row.get("team")
            if not t:
                continue
            tid = str(t.get("id"))
            logo_val = t.get("logo")
            badge = f"https://sportapi.ai/api/teams/{tid}/logo" if logo_val else None

            prov_t = ProviderTeam(
                id=tid,
                name=t.get("name", "Unknown"),
                short_name=t.get("short_name") or t.get("name"),
                country=country_name,
                league_id=str(league_meta.get("id", target_id)),
                league_name=comp_name,
                badge_url=badge,
            )
            teams.append(prov_t)
            self._cached_teams[tid] = {"team": t}
            if t.get("slug"):
                self._cached_teams[t["slug"]] = {"team": t}

        # Cache by both requested ID and resolved ID
        self._cached_league_teams[league_id] = teams
        self._cached_league_teams[target_id] = teams
        return teams

    def search_teams(self, query: str) -> list[ProviderTeam]:
        """Search clubs directly on SportAPI.ai without burning requests on short keystrokes."""
        q = query.strip()
        if not q or len(q) < 2:
            return []

        lowered = q.lower()

        # 1. Search in cached league rosters first (instant response, 0 API calls burned)
        matched: list[ProviderTeam] = []
        for teams_list in self._cached_league_teams.values():
            for t in teams_list:
                if lowered in t.name.lower() or (t.short_name and lowered in t.short_name.lower()):
                    if not any(m.id == t.id for m in matched):
                        matched.append(t)
        if matched:
            return matched

        # 2. Check canonical known club slugs
        matched_slugs: list[str] = []
        for key, slug in KNOWN_SPORTAPI_SLUGS.items():
            if lowered == key or (len(lowered) >= 3 and (key.startswith(lowered) or lowered in key)):
                if slug not in matched_slugs:
                    matched_slugs.append(slug)

        if matched_slugs:
            for s in matched_slugs[:4]:  # limit to max 4 lookups
                if s in self._cached_teams:
                    cached_data = self._cached_teams[s]
                    t = cached_data.get("team", {})
                    tid = str(t.get("id", s))
                    league = t.get("league", {})
                    matched.append(
                        ProviderTeam(
                            id=tid,
                            name=t.get("name", s.replace("-", " ").title()),
                            short_name=t.get("short_name") or t.get("name"),
                            country=t.get("country", "Europe"),
                            league_id=str(league.get("id", "LEAG")) if isinstance(league, dict) else "LEAG",
                            league_name=league.get("name", "League") if isinstance(league, dict) else "League",
                            badge_url=f"https://sportapi.ai/api/teams/{tid}/logo" if t.get("logo_file") else None,
                        )
                    )
                else:
                    data, _ = self._get(f"/teams/slug/{s}")
                    if data and data.get("team"):
                        t = data["team"]
                        tid = str(t.get("id"))
                        self._cached_teams[tid] = data
                        self._cached_teams[s] = data
                        league = t.get("league", {})
                        matched.append(
                            ProviderTeam(
                                id=tid,
                                name=t.get("name", s.replace("-", " ").title()),
                                short_name=t.get("short_name") or t.get("name"),
                                country=t.get("country", "Europe"),
                                league_id=str(league.get("id", "LEAG")) if isinstance(league, dict) else "LEAG",
                                league_name=league.get("name", "League") if isinstance(league, dict) else "League",
                                badge_url=f"https://sportapi.ai/api/teams/{tid}/logo" if t.get("logo_file") else None,
                            )
                        )
            if matched:
                return matched

        # 3. If query is a complete slug with >= 4 characters and no fragments
        if len(q) >= 4 and not any(q.endswith(ch) for ch in ["-", " "]):
            slug = self._to_slug(q)
            if slug and slug not in matched_slugs:
                data, _ = self._get(f"/teams/slug/{slug}")
                if data and data.get("team"):
                    t = data["team"]
                    tid = str(t.get("id"))
                    self._cached_teams[tid] = data
                    self._cached_teams[slug] = data
                    league = t.get("league", {})
                    return [
                        ProviderTeam(
                            id=tid,
                            name=t.get("name", q.title()),
                            short_name=t.get("short_name") or t.get("name"),
                            country=t.get("country", "Europe"),
                            league_id=str(league.get("id", "LEAG")) if isinstance(league, dict) else "LEAG",
                            league_name=league.get("name", "League") if isinstance(league, dict) else "League",
                            badge_url=f"https://sportapi.ai/api/teams/{tid}/logo" if t.get("logo_file") else None,
                        )
                    ]

        # No live match found on SportAPI.ai — return empty list (no synthetic data)
        return []

    def get_team(self, team_id: str) -> ProviderTeam | None:
        """Fetch verified team details directly from SportAPI.ai."""
        endpoint = f"/teams/{team_id}" if team_id.isdigit() else f"/teams/slug/{self._to_slug(team_id)}"
        data, _ = self._get(endpoint)
        if not data or not data.get("team"):
            return None

        t = data["team"]
        tid = str(t.get("id", team_id))
        self._cached_teams[tid] = data
        league = t.get("league", {})
        return ProviderTeam(
            id=tid,
            name=t.get("name", "Unknown"),
            short_name=t.get("short_name") or t.get("name"),
            country=t.get("country", "Europe"),
            league_id=str(league.get("id", "LEAG")) if isinstance(league, dict) else "LEAG",
            league_name=league.get("name", "League") if isinstance(league, dict) else "League",
            badge_url=f"https://sportapi.ai/api/teams/{tid}/logo" if t.get("logo_file") else None,
        )

    def _fetch_team_bundle(self, team_id: str) -> dict[str, Any] | None:
        """Retrieve team payload (contains results, upcoming, and squad)."""
        if team_id in self._cached_teams:
            return self._cached_teams[team_id]
        endpoint = f"/teams/{team_id}" if team_id.isdigit() else f"/teams/slug/{self._to_slug(team_id)}"
        data, _ = self._get(endpoint)
        if not data and team_id.isdigit():
            from app.services.team_intelligence import CLUB_ROSTERS
            for slug, c in CLUB_ROSTERS.items():
                if str(c.get("id")) == team_id or c.get("short_name", "").lower() == team_id:
                    data, _ = self._get(f"/teams/slug/{self._to_slug(slug)}")
                    if data:
                        break

        if data:
            self._cached_teams[team_id] = data
            if data.get("team", {}).get("id"):
                self._cached_teams[str(data["team"]["id"])] = data
            return data
        return None

    def _parse_fixture_item(self, item: dict[str, Any]) -> ProviderMatch:
        """Convert a SportAPI.ai fixture into standard ProviderMatch."""
        fix_id = str(item.get("id", ""))
        kickoff_str = item.get("kickoff_utc") or item.get("datetime") or item.get("date")

        try:
            if kickoff_str and "T" in str(kickoff_str):
                kickoff = datetime.fromisoformat(str(kickoff_str).replace("Z", "+00:00"))
            elif kickoff_str:
                kickoff = datetime.fromisoformat(f"{kickoff_str}T15:00:00+00:00")
            else:
                kickoff = datetime.now(timezone.utc)
        except Exception:
            kickoff = datetime.now(timezone.utc)

        raw_status = (item.get("status") or "").strip().lower()
        raw_min = str(item.get("minute") or "").strip().replace("'", "")
        clean_min_upper = raw_min.upper()

        parsed_min = None
        if clean_min_upper == "HT":
            status = "halftime"
            parsed_min = 45
        elif clean_min_upper == "FT":
            status = "finished"
            parsed_min = 90
        elif "+" in raw_min:
            # Handle stoppage time e.g. "45+2" -> 47
            parts = raw_min.split("+")
            if parts[0].isdigit() and len(parts) > 1 and parts[1].isdigit():
                parsed_min = int(parts[0]) + int(parts[1])
            elif parts[0].isdigit():
                parsed_min = int(parts[0])
            status = "halftime" if (parsed_min and parsed_min <= 48 and raw_status in ("1h", "ht", "live")) else "live"
        elif raw_min.isdigit():
            parsed_min = int(raw_min)
            if raw_status in ("finished", "ft", "completed", "aet", "pen"):
                status = "finished"
            elif raw_status == "ht" or (parsed_min == 45 and raw_status in ("live", "1h")):
                status = "halftime"
            elif raw_status in ("live", "1h", "2h", "in_play"):
                status = "live"
            else:
                status = "live" if parsed_min > 0 else "scheduled"
        else:
            if raw_status in ("finished", "ft", "completed", "aet", "pen"):
                status = "finished"
                parsed_min = 90
            elif raw_status in ("ht", "half-time", "halftime"):
                status = "halftime"
                parsed_min = 45
            elif raw_status in ("live", "1h", "2h", "in_play"):
                status = "live"
            else:
                status = "scheduled"

        home_team_name = item.get("home_team") or item.get("home_short") or "Home"
        away_team_name = item.get("away_team") or item.get("away_short") or "Away"

        events_data: list[ProviderMatchEvent] = []
        for i, ev in enumerate(item.get("events") or []):
            min_val = 0
            ev_m = ev.get("minute")
            if ev_m is not None:
                clean_m = str(ev_m).replace("'", "").strip()
                if clean_m.isdigit():
                    min_val = int(clean_m)

            side = (ev.get("team_side") or "").lower()
            team = home_team_name if side == "home" else away_team_name if side == "away" else (ev.get("team_name") or ev.get("team") or "Club")

            raw_type = (ev.get("event_type") or ev.get("type") or "goal").lower()
            detail = ev.get("detail") or ev.get("description") or ev.get("extra_info") or ""
            is_injury = "injury" in str(detail).lower() or "injured" in str(detail).lower() or "injury" in raw_type

            p_name = ev.get("player_name") or ev.get("player") or "Player"
            ev_id = str(ev.get("id") or f"{fix_id}-ev-{min_val}-{i}")

            if "sub" in raw_type and is_injury:
                injured_p, clean_sub = _extract_injured_player_and_clean_sub(ev.get("extra_info") or detail)
                if injured_p:
                    events_data.append(
                        ProviderMatchEvent(
                            id=f"{fix_id}-inj-{min_val}-{i}",
                            event_type="injury",
                            minute=min_val,
                            player_name=injured_p,
                            team_name=team,
                            event_detail="Forced off due to injury",
                        )
                    )
                events_data.append(
                    ProviderMatchEvent(
                        id=ev_id,
                        event_type="substitution",
                        minute=min_val,
                        player_name=p_name,
                        team_name=team,
                        event_detail=clean_sub,
                    )
                )
            elif is_injury:
                events_data.append(
                    ProviderMatchEvent(
                        id=ev_id,
                        event_type="injury",
                        minute=min_val,
                        player_name=p_name,
                        team_name=team,
                        event_detail=detail or "Forced off due to injury",
                    )
                )
            else:
                if "sub" in raw_type:
                    evt_type = "substitution"
                    if ev.get("extra_info"):
                        detail = f"Off: {ev.get('extra_info')}"
                elif "red" in raw_type:
                    evt_type = "red_card"
                elif "yellow" in raw_type or "card" in raw_type:
                    evt_type = "yellow_card"
                elif "goal" in raw_type:
                    evt_type = "goal"
                else:
                    evt_type = raw_type

                events_data.append(
                    ProviderMatchEvent(
                        id=ev_id,
                        event_type=evt_type,
                        minute=min_val,
                        player_name=p_name,
                        team_name=team,
                        event_detail=detail,
                    )
                )

        return ProviderMatch(
            id=fix_id,
            home_team_id=str(item.get("home_id", "")),
            home_team_name=home_team_name,
            away_team_id=str(item.get("away_id", "")),
            away_team_name=away_team_name,
            kickoff_time=kickoff,
            status=status,
            home_score=item.get("home_score"),
            away_score=item.get("away_score"),
            minute=parsed_min,
            league_name=item.get("league_name") or "League",
            venue=item.get("home_stadium") or "Stadium",
            events=events_data,
            raw_data=item,
        )

    def _extract_all_matches(self, bundle: dict[str, Any] | None) -> list[dict[str, Any]]:
        """Extract all raw match items from a SportAPI team payload."""
        if not bundle:
            return []
        matches: list[dict[str, Any]] = []
        if "matches" in bundle and isinstance(bundle["matches"], list):
            matches.extend(bundle["matches"])
        if "upcoming" in bundle and isinstance(bundle["upcoming"], list):
            matches.extend(bundle["upcoming"])
        if "results" in bundle and isinstance(bundle["results"], list):
            matches.extend(bundle["results"])
        return matches

    def get_team_fixtures(self, team_id: str) -> list[ProviderMatch]:
        """Fetch upcoming scheduled matches from SportAPI.ai."""
        bundle = self._fetch_team_bundle(team_id)
        raw_matches = self._extract_all_matches(bundle)
        matches: list[ProviderMatch] = []
        for item in raw_matches:
            raw_status = (item.get("status") or "").lower()
            if raw_status in ("scheduled", "timed", "not_started", "ns", "upcoming", ""):
                matches.append(self._parse_fixture_item(item))
                if len(matches) >= 5:
                    break
        return matches

    def get_team_recent_results(self, team_id: str) -> list[ProviderMatch]:
        """Fetch finished recent results from SportAPI.ai."""
        bundle = self._fetch_team_bundle(team_id)
        raw_matches = self._extract_all_matches(bundle)
        matches: list[ProviderMatch] = []
        for item in raw_matches:
            raw_status = (item.get("status") or "").lower()
            if raw_status in ("finished", "ft", "completed", "aet", "pen"):
                matches.append(self._parse_fixture_item(item))
                if len(matches) >= 5:
                    break
        return matches

    def resolve_fixture_by_teams(
        self,
        home_team: str,
        away_team: str,
        match_date: Any = None,
        team_id: str | None = None,
        current_id: str | None = None,
    ) -> str | None:
        """Dynamically resolve any fixture to SportAPI's native fixture ID.

        Searches fixtures for the tracked team (or searches team) and matches by
        normalized team names and kickoff date. Completely dynamic, provider-agnostic workaround.
        """
        cid = str(current_id).strip() if current_id else None
        if cid and cid in self._fixture_id_bridge:
            return self._fixture_id_bridge[cid]

        # 1. Collect candidate matches from known team bundles or by querying
        all_matches: list[dict[str, Any]] = []
        candidate_team_ids: list[str] = [team_id] if team_id else []

        if not candidate_team_ids:
            for t_name in (home_team, away_team):
                if not t_name:
                    continue
                found = self.search_teams(t_name)
                if found:
                    candidate_team_ids.append(found[0].id)

        for tid in candidate_team_ids:
            if not tid:
                continue
            bundle = self._fetch_team_bundle(tid)
            matches = self._extract_all_matches(bundle)
            all_matches.extend(matches)

        # Also inspect globally cached bundles
        for cached_bundle in _GLOBAL_TEAM_CACHE.values():
            all_matches.extend(self._extract_all_matches(cached_bundle))

        # 2. Check candidate matches using cross-provider fuzzy matching
        for m in all_matches:
            m_id = str(m.get("id"))
            m_home = m.get("home_team")
            m_away = m.get("away_team")
            m_date = m.get("date")
            if is_matching_fixture(home_team, away_team, match_date, m_home, m_away, m_date):
                if cid:
                    self._fixture_id_bridge[cid] = m_id
                return m_id

        # 3. If cid already looks like a valid SportAPI numeric ID (>= 7 digits)
        if cid and cid.isdigit() and len(cid) >= 7:
            self._fixture_id_bridge[cid] = cid
            return cid

        return cid

    def _resolve_sportapi_fixture_id(
        self,
        match_id: str,
        home_team: str | None = None,
        away_team: str | None = None,
        match_date: Any = None,
        team_id: str | None = None,
    ) -> str:
        """Resolve fixture ID to SportAPI native ID using dynamic bridge."""
        if not match_id:
            return str(match_id)
        cid = str(match_id).strip()
        if cid in self._fixture_id_bridge:
            return self._fixture_id_bridge[cid]

        if home_team and away_team:
            resolved = self.resolve_fixture_by_teams(home_team, away_team, match_date, team_id, cid)
            if resolved:
                return resolved

        # Check globally cached bundles
        for cached_bundle in _GLOBAL_TEAM_CACHE.values():
            for m in self._extract_all_matches(cached_bundle):
                m_id = str(m.get("id"))
                m_home = m.get("home_team")
                m_away = m.get("away_team")
                m_date = m.get("date")
                if home_team and away_team and is_matching_fixture(home_team, away_team, match_date, m_home, m_away, m_date):
                    self._fixture_id_bridge[cid] = m_id
                    return m_id

        return cid

    def get_match(
        self,
        match_id: str,
        home_team: str | None = None,
        away_team: str | None = None,
        match_date: Any = None,
        team_id: str | None = None,
    ) -> ProviderMatch | None:
        """Fetch real-time fixture details (scores, minute, status, events) directly by match ID."""
        real_id = self._resolve_sportapi_fixture_id(match_id, home_team, away_team, match_date, team_id)
        data, _ = self._get(f"/fixtures/{real_id}")
        if data and data.get("fixture"):
            pm = self._parse_fixture_item(data["fixture"])
            pm.events = self.get_match_events(real_id, home_team, away_team, match_date, team_id)
            return pm
        return None

    def get_live_match_for_team(self, team_id: str) -> ProviderMatch | None:
        """Fetch current live match for team from SportAPI.ai."""
        bundle = self._fetch_team_bundle(team_id)
        raw_matches = self._extract_all_matches(bundle)
        for item in raw_matches:
            raw_status = (item.get("status") or "").lower()
            if raw_status in ("live", "1h", "2h", "ht", "in_play") or str(item.get("minute") or "").strip().upper() == "HT":
                fix_id = str(item.get("id"))
                # Query detailed fixture to get authentic live minute and real-time events
                fix_data, _ = self._get(f"/fixtures/{fix_id}")
                if fix_data and fix_data.get("fixture"):
                    return self._parse_fixture_item(fix_data["fixture"])
                return self._parse_fixture_item(item)
        return None

    def get_match_events(
        self,
        match_id: str,
        home_team: str | None = None,
        away_team: str | None = None,
        match_date: Any = None,
        team_id: str | None = None,
    ) -> list[ProviderMatchEvent]:
        """Fetch real-time events for a specific match ID."""
        real_id = self._resolve_sportapi_fixture_id(match_id, home_team, away_team, match_date, team_id)
        # 1. Fetch fixture to get team names and any embedded events
        fix_data, _ = self._get(f"/fixtures/{real_id}")
        home_name = "Home"
        away_name = "Away"
        raw_events = []

        if fix_data and fix_data.get("fixture"):
            fix = fix_data["fixture"]
            home_name = fix.get("home_team") or fix.get("home_short") or "Home"
            away_name = fix.get("away_team") or fix.get("away_short") or "Away"
            raw_events = fix.get("events") or []

        # 2. Also query /fixtures/{match_id}/events if fixture events was empty
        if not raw_events:
            ev_data, _ = self._get(f"/fixtures/{real_id}/events")
            if ev_data:
                raw_events = ev_data.get("data") or ev_data.get("events") or []

        events: list[ProviderMatchEvent] = []
        for i, ev in enumerate(raw_events):
            min_val = 0
            raw_m = ev.get("minute")
            if raw_m is not None:
                clean_m = str(raw_m).replace("'", "").strip()
                if clean_m.isdigit():
                    min_val = int(clean_m)

            side = (ev.get("team_side") or "").lower()
            team = home_name if side == "home" else away_name if side == "away" else (ev.get("team_name") or ev.get("team") or "Club")

            raw_type = (ev.get("event_type") or ev.get("type") or "goal").lower()
            detail = ev.get("detail") or ev.get("description") or ev.get("extra_info") or ""
            is_injury = "injury" in str(detail).lower() or "injured" in str(detail).lower() or "injury" in raw_type

            p_name = ev.get("player_name") or ev.get("player") or "Player"
            ev_id = str(ev.get("id") or f"{match_id}-ev-{min_val}-{i}")

            if "sub" in raw_type and is_injury:
                injured_p, clean_sub = _extract_injured_player_and_clean_sub(ev.get("extra_info") or detail)
                if injured_p:
                    events.append(
                        ProviderMatchEvent(
                            id=f"{match_id}-inj-{min_val}-{i}",
                            event_type="injury",
                            minute=min_val,
                            player_name=injured_p,
                            team_name=team,
                            event_detail="Forced off due to injury",
                        )
                    )
                events.append(
                    ProviderMatchEvent(
                        id=ev_id,
                        event_type="substitution",
                        minute=min_val,
                        player_name=p_name,
                        team_name=team,
                        event_detail=clean_sub,
                    )
                )
            elif is_injury:
                events.append(
                    ProviderMatchEvent(
                        id=ev_id,
                        event_type="injury",
                        minute=min_val,
                        player_name=p_name,
                        team_name=team,
                        event_detail=detail or "Forced off due to injury",
                    )
                )
            else:
                if "sub" in raw_type:
                    evt_type = "substitution"
                    if ev.get("extra_info"):
                        detail = f"Off: {ev.get('extra_info')}"
                elif "red" in raw_type:
                    evt_type = "red_card"
                elif "yellow" in raw_type or "card" in raw_type:
                    evt_type = "yellow_card"
                elif "goal" in raw_type:
                    evt_type = "goal"
                else:
                    evt_type = raw_type

                events.append(
                    ProviderMatchEvent(
                        id=ev_id,
                        event_type=evt_type,
                        minute=min_val,
                        player_name=p_name,
                        team_name=team,
                        event_detail=detail,
                    )
                )
        return events

    def get_match_statistics(
        self,
        match_id: str,
        home_team: str | None = None,
        away_team: str | None = None,
        match_date: Any = None,
        team_id: str | None = None,
    ) -> dict[str, str]:
        """Fetch authentic possession, shots, and passes from SportAPI.ai."""
        real_id = self._resolve_sportapi_fixture_id(match_id, home_team, away_team, match_date, team_id)
        data, _ = self._get(f"/fixtures/{real_id}/stats")
        if not data:
            return {}

        data_block = data.get("data")
        if isinstance(data_block, dict) and "home" in data_block and "away" in data_block:
            h = data_block.get("home", {})
            a = data_block.get("away", {})
            stats_dict: dict[str, str] = {}
            if "shots" in h or "shots" in a:
                stats_dict["shots"] = f"{h.get('shots', 0)} - {a.get('shots', 0)}"
            if "shots_on_target" in h or "shots_on_target" in a:
                stats_dict["shots_on_target"] = f"{h.get('shots_on_target', 0)} - {a.get('shots_on_target', 0)}"
            if "shots_off_target" in h or "shots_off_target" in a:
                stats_dict["shots_off_target"] = f"{h.get('shots_off_target', 0)} - {a.get('shots_off_target', 0)}"
            if "total_passes" in h or "total_passes" in a:
                stats_dict["total_passes"] = f"{h.get('total_passes', 0)} - {a.get('total_passes', 0)}"
            if "pass_accuracy" in h or "pass_accuracy" in a:
                stats_dict["pass_accuracy"] = f"{h.get('pass_accuracy', 0)}% - {a.get('pass_accuracy', 0)}%"
            if "tackles" in h or "tackles" in a:
                stats_dict["tackles"] = f"{h.get('tackles', 0)} - {a.get('tackles', 0)}"
            if "saves" in h or "saves" in a:
                stats_dict["goalkeeper_saves"] = f"{h.get('saves', 0)} - {a.get('saves', 0)}"
            if "fouls" in h or "fouls" in a:
                stats_dict["fouls"] = f"{h.get('fouls', 0)} - {a.get('fouls', 0)}"
            if "yellow_cards" in h or "yellow_cards" in a:
                stats_dict["yellow_cards"] = f"{h.get('yellow_cards', 0)} - {a.get('yellow_cards', 0)}"
            if "possession" in h or "possession" in a:
                stats_dict["possession"] = f"{h.get('possession', '50%')} - {a.get('possession', '50%')}"
            return stats_dict

        if data.get("stats"):
            st = data["stats"]
            return {
                "possession": f"{st.get('home_possession', '50%')} - {st.get('away_possession', '50%')}",
                "shots": f"{st.get('home_shots', '0')} - {st.get('away_shots', '0')}",
                "corners": f"{st.get('home_corners', '0')} - {st.get('away_corners', '0')}",
                "fouls": f"{st.get('home_fouls', '0')} - {st.get('away_fouls', '0')}",
            }

        return {}

    def get_match_lineup(
        self,
        match_id: str,
        home_team: str | None = None,
        away_team: str | None = None,
        match_date: Any = None,
        team_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Fetch real-time starting XIs and substitutes from SportAPI.ai."""
        real_id = self._resolve_sportapi_fixture_id(match_id, home_team, away_team, match_date, team_id)
        data, _ = self._get(f"/fixtures/{real_id}/lineups")
        if not data or not data.get("available") or not data.get("data"):
            return None

        lineups_data = data["data"]
        home_raw = lineups_data.get("home", {})
        away_raw = lineups_data.get("away", {})

        def _map_players(player_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
            mapped = []
            for p in player_list:
                mapped.append({
                    "number": p.get("shirt") or 0,
                    "name": p.get("name") or "Player",
                    "pos": p.get("position") or "Player",
                    "captain": bool(p.get("is_captain")),
                })
            return mapped

        home_starters = _map_players(home_raw.get("starters", []))
        away_starters = _map_players(away_raw.get("starters", []))

        home_bench = [p.get("name") for p in home_raw.get("subs", []) if p.get("name")]
        away_bench = [p.get("name") for p in away_raw.get("subs", []) if p.get("name")]

        if not home_starters and not away_starters:
            return None

        return {
            "home_starting_xi": home_starters,
            "away_starting_xi": away_starters,
            "home_bench": home_bench,
            "away_bench": away_bench,
            "is_confirmed": True,
            "status_badge": "Official Confirmed Starting XI",
            "release_note": "Official team sheet published by competition officials.",
        }

    def test_connection(self) -> dict[str, Any]:
        """Test SportAPI.ai credentials, header authentication, and rate limit status."""
        try:
            data, headers = self._get("/leagues")
            if data is not None and (data.get("success") or "leagues" in data or isinstance(data, list)):
                limit = headers.get("x-ratelimit-limit") or "2000"
                remaining = headers.get("x-ratelimit-remaining") or "Active"
                return {
                    "status": "ok",
                    "provider": "sportapi",
                    "plan": "SportAPI.ai Free Tier (2,000 calls/day)",
                    "requests_used": 0,
                    "requests_limit": int(limit) if limit.isdigit() else 2000,
                    "message": f"Successfully connected to SportAPI.ai ({remaining} calls remaining today).",
                }

            # Fallback team test
            data2, headers2 = self._get("/teams/slug/southampton")
            if data2 and data2.get("success"):
                return {
                    "status": "ok",
                    "provider": "sportapi",
                    "message": "Successfully connected to SportAPI.ai football database.",
                }

            return {
                "status": "error",
                "provider": "sportapi",
                "message": "Could not authenticate with SportAPI.ai. Please check your X-Api-Key (sk_live_...).",
            }
        except Exception as exc:
            return {
                "status": "error",
                "provider": "sportapi",
                "message": f"Connection to SportAPI.ai failed: {str(exc)}",
            }
