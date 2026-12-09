"""Mock Football Data Provider for local development and quota-free testing."""

from datetime import datetime, timedelta, timezone
from typing import Any
from app.providers.base import (
    DEFAULT_POPULAR_LEAGUES,
    FootballDataProvider,
    ProviderLeague,
    ProviderMatch,
    ProviderMatchEvent,
    ProviderTeam,
)


class MockFootballDataProvider(FootballDataProvider):
    """In-memory realistic mock provider that supplies teams, fixtures, results,

    and simulated live match states without hitting external APIs.
    """

    def __init__(self) -> None:
        self._provider_name = "mock"
        self._teams: dict[str, ProviderTeam] = {
            "mock-arsenal": ProviderTeam(
                id="mock-arsenal",
                name="Arsenal FC",
                short_name="Arsenal",
                country="England",
                league_id="PL",
                league_name="Premier League",
            ),
            "mock-mancity": ProviderTeam(
                id="mock-mancity",
                name="Manchester City",
                short_name="Man City",
                country="England",
                league_id="PL",
                league_name="Premier League",
            ),
            "mock-chelsea": ProviderTeam(
                id="mock-chelsea",
                name="Chelsea FC",
                short_name="Chelsea",
                country="England",
                league_id="PL",
                league_name="Premier League",
            ),
            "mock-liverpool": ProviderTeam(
                id="mock-liverpool",
                name="Liverpool FC",
                short_name="Liverpool",
                country="England",
                league_id="PL",
                league_name="Premier League",
            ),
            "mock-realmadrid": ProviderTeam(
                id="mock-realmadrid",
                name="Real Madrid CF",
                short_name="Real Madrid",
                country="Spain",
                league_id="PD",
                league_name="La Liga",
            ),
            "mock-barcelona": ProviderTeam(
                id="mock-barcelona",
                name="FC Barcelona",
                short_name="Barcelona",
                country="Spain",
                league_id="PD",
                league_name="La Liga",
            ),
            "mock-bayern": ProviderTeam(
                id="mock-bayern",
                name="Bayern Munich",
                short_name="Bayern",
                country="Germany",
                league_id="BL1",
                league_name="Bundesliga",
            ),
            "mock-psg": ProviderTeam(
                id="mock-psg",
                name="Paris Saint-Germain",
                short_name="PSG",
                country="France",
                league_id="FL1",
                league_name="Ligue 1",
            ),
        }

        # Dynamic simulation state for live matches
        # Map: team_id -> live match object
        self._live_matches: dict[str, ProviderMatch] = {}
        self._init_club_rosters()
        self._init_default_live_match()

    def _init_club_rosters(self) -> None:
        """Populate the mock team directory with all top European and international clubs."""
        from app.services.team_intelligence import CLUB_ROSTERS

        for slug, c in CLUB_ROSTERS.items():
            team_id = f"mock-{c.get('short_name', slug).lower().replace(' ', '')}"
            prov_team = ProviderTeam(
                id=team_id,
                name=c["name"],
                short_name=c.get("short_name", c["name"]),
                country=c.get("country", "Europe"),
                league_id=c.get("league", "League")[:3].upper(),
                league_name=c.get("league", "League"),
                badge_url=c.get("badge_url"),
            )
            self._teams[team_id] = prov_team
            self._teams[str(c.get("id"))] = prov_team

    def reset(self) -> None:
        """Reset the mock provider's simulated matches to initial default state."""
        self._live_matches.clear()
        self._init_default_live_match()

    @property
    def provider_name(self) -> str:
        return self._provider_name

    def get_leagues(self) -> list[ProviderLeague]:
        """Fetch popular leagues supported in mock mode."""
        return [
            ProviderLeague(
                id=l["id"],
                name=l["name"],
                country=l["country"],
                slug=l["id"],
                flag=l.get("flag"),
            )
            for l in DEFAULT_POPULAR_LEAGUES
        ]

    def get_league_teams(self, league_id: str) -> list[ProviderTeam]:
        """Fetch all teams belonging to a league in mock mode."""
        matched_league_name = None
        matched_fd_code = None
        for l in DEFAULT_POPULAR_LEAGUES:
            if league_id in (l["id"], l.get("sportapi_id"), l.get("apisports_id"), l.get("fd_code")):
                matched_league_name = l["name"]
                matched_fd_code = l.get("fd_code")
                break

        results: list[ProviderTeam] = []
        seen = set()
        for t in self._teams.values():
            if t.name in seen:
                continue
            matches = False
            if matched_league_name and t.league_name and matched_league_name.lower() in t.league_name.lower():
                matches = True
            elif matched_fd_code and t.league_id == matched_fd_code:
                matches = True
            elif t.league_id == league_id:
                matches = True
            if matches:
                seen.add(t.name)
                results.append(t)
        return results

    def _init_default_live_match(self) -> None:
        """Initialize a default simulated live match for Arsenal vs Chelsea."""
        now = datetime.now(timezone.utc)
        live_match = ProviderMatch(
            id="mock-match-live-1",
            home_team_id="mock-arsenal",
            home_team_name="Arsenal FC",
            away_team_id="mock-chelsea",
            away_team_name="Chelsea FC",
            kickoff_time=now - timedelta(minutes=38),
            status="live",
            league_name="Premier League",
            venue="Emirates Stadium",
            home_score=1,
            away_score=0,
            minute=38,
            events=[
                ProviderMatchEvent(
                    id="mock-evt-1",
                    event_type="goal",
                    minute=23,
                    player_name="Bukayo Saka",
                    team_name="Arsenal FC",
                    event_detail="Left-footed shot from inside the box into the top corner.",
                ),
                ProviderMatchEvent(
                    id="mock-evt-2",
                    event_type="yellow_card",
                    minute=31,
                    player_name="Moises Caicedo",
                    team_name="Chelsea FC",
                    event_detail="Tactical foul in the midfield.",
                ),
                ProviderMatchEvent(
                    id="mock-evt-3",
                    event_type="substitution",
                    minute=35,
                    player_name="Malo Gusto (IN) - Reece James (OUT)",
                    team_name="Chelsea FC",
                    event_detail="Tactical substitution: Reece James unable to continue.",
                ),
            ],
            raw_data={"simulated": True, "source": "MockFootballDataProvider"},
        )
        self._live_matches["mock-arsenal"] = live_match
        self._live_matches["mock-chelsea"] = live_match

    def search_teams(self, query: str) -> list[ProviderTeam]:
        """Search mock teams by case-insensitive name, short name, or country."""
        q = query.strip().lower()
        if not q:
            return list({t.name: t for t in self._teams.values()}.values())

        matched: dict[str, ProviderTeam] = {}
        for team in self._teams.values():
            if (
                q in team.name.lower()
                or (team.short_name and q in team.short_name.lower())
                or (team.country and q in team.country.lower())
                or (team.league_name and q in team.league_name.lower())
            ):
                matched[team.name] = team

        if matched:
            return list(matched.values())

        # If not found, return empty list (no synthetic or assumed clubs)
        return []

    def get_team(self, team_id: str) -> ProviderTeam | None:
        """Get team by provider ID, or None if unknown."""
        if team_id in self._teams:
            return self._teams[team_id]

        slug = team_id.replace("mock-", "").lower()
        from app.services.team_intelligence import CLUB_ROSTERS
        if slug in CLUB_ROSTERS:
            c = CLUB_ROSTERS[slug]
            prov_team = ProviderTeam(
                id=team_id,
                name=c["name"],
                short_name=c.get("short_name", c["name"]),
                country=c.get("country", "Europe"),
                league_id=c.get("league", "League")[:3].upper(),
                league_name=c.get("league", "League"),
                badge_url=c.get("badge_url"),
            )
            self._teams[team_id] = prov_team
            return prov_team

        return None

    def get_team_fixtures(self, team_id: str) -> list[ProviderMatch]:
        """Return scheduled upcoming fixtures for the team."""
        team = self.get_team(team_id)
        if not team:
            return []


        now = datetime.now(timezone.utc)
        fixtures: list[ProviderMatch] = []

        if team_id == "mock-arsenal":
            fixtures.append(
                ProviderMatch(
                    id="mock-match-fix-1",
                    home_team_id="mock-arsenal",
                    home_team_name="Arsenal FC",
                    away_team_id="mock-mancity",
                    away_team_name="Manchester City",
                    kickoff_time=now + timedelta(days=3, hours=4),
                    status="scheduled",
                    league_name="Premier League",
                    venue="Emirates Stadium",
                )
            )
            fixtures.append(
                ProviderMatch(
                    id="mock-match-fix-2",
                    home_team_id="mock-liverpool",
                    home_team_name="Liverpool FC",
                    away_team_id="mock-arsenal",
                    away_team_name="Arsenal FC",
                    kickoff_time=now + timedelta(days=8, hours=2),
                    status="scheduled",
                    league_name="Premier League",
                    venue="Anfield",
                )
            )
            fixtures.append(
                ProviderMatch(
                    id="mock-match-fix-3",
                    home_team_id="mock-arsenal",
                    home_team_name="Arsenal FC",
                    away_team_id="mock-chelsea",
                    away_team_name="Chelsea FC",
                    kickoff_time=now + timedelta(days=14, hours=1),
                    status="scheduled",
                    league_name="Premier League",
                    venue="Emirates Stadium",
                )
            )
        elif team_id == "mock-barcelona":
            fixtures.append(
                ProviderMatch(
                    id="mock-match-fix-4",
                    home_team_id="mock-realmadrid",
                    home_team_name="Real Madrid CF",
                    away_team_id="mock-barcelona",
                    away_team_name="FC Barcelona",
                    kickoff_time=now + timedelta(days=4, hours=6),
                    status="scheduled",
                    league_name="La Liga",
                    venue="Santiago Bernabéu",
                )
            )
            fixtures.append(
                ProviderMatch(
                    id="mock-match-fix-5",
                    home_team_id="mock-barcelona",
                    home_team_name="FC Barcelona",
                    away_team_id="mock-atletico",
                    away_team_name="Atlético Madrid",
                    kickoff_time=now + timedelta(days=10, hours=3),
                    status="scheduled",
                    league_name="La Liga",
                    venue="Spotify Camp Nou",
                )
            )
            fixtures.append(
                ProviderMatch(
                    id="mock-match-fix-6",
                    home_team_id="mock-sevilla",
                    home_team_name="Sevilla FC",
                    away_team_id="mock-barcelona",
                    away_team_name="FC Barcelona",
                    kickoff_time=now + timedelta(days=16, hours=5),
                    status="scheduled",
                    league_name="La Liga",
                    venue="Ramón Sánchez-Pizjuán",
                )
            )
        else:
            # Generic upcoming matches (3 matches)
            opponents = ["City Rivals", "United Warriors", "Athletic Stars"]
            for idx, opp in enumerate(opponents, 1):
                fixtures.append(
                    ProviderMatch(
                        id=f"mock-match-fix-{team_id}-{idx}",
                        home_team_id=team_id,
                        home_team_name=team.name,
                        away_team_id=f"mock-opp-{idx}",
                        away_team_name=opp,
                        kickoff_time=now + timedelta(days=3 * idx, hours=2),
                        status="scheduled",
                        league_name=team.league_name or "Championship",
                        venue="Home Arena",
                    )
                )

        return fixtures

    def get_team_recent_results(self, team_id: str) -> list[ProviderMatch]:
        """Return completed past matches with final scores."""
        team = self.get_team(team_id)
        if not team:
            return []


        now = datetime.now(timezone.utc)
        results: list[ProviderMatch] = []

        if team_id == "mock-arsenal":
            results.append(
                ProviderMatch(
                    id="mock-match-res-1",
                    home_team_id="mock-arsenal",
                    home_team_name="Arsenal FC",
                    away_team_id="mock-liverpool",
                    away_team_name="Liverpool FC",
                    kickoff_time=now - timedelta(days=4),
                    status="finished",
                    league_name="Premier League",
                    venue="Emirates Stadium",
                    home_score=2,
                    away_score=1,
                    events=[
                        ProviderMatchEvent(
                            id="evt-res-1",
                            event_type="goal",
                            minute=14,
                            player_name="Bukayo Saka",
                            team_name="Arsenal FC",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-2",
                            event_type="goal",
                            minute=53,
                            player_name="Virgil van Dijk",
                            team_name="Liverpool FC",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-sub-1",
                            event_type="substitution",
                            minute=67,
                            player_name="Gabriel Jesus (IN) - Kai Havertz (OUT)",
                            team_name="Arsenal FC",
                            event_detail="Tactical attacking substitution.",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-3",
                            event_type="goal",
                            minute=78,
                            player_name="Gabriel Martinelli",
                            team_name="Arsenal FC",
                        ),
                    ],
                )
            )
            results.append(
                ProviderMatch(
                    id="mock-match-res-ars-2",
                    home_team_id="mock-newcastle",
                    home_team_name="Newcastle United",
                    away_team_id="mock-arsenal",
                    away_team_name="Arsenal FC",
                    kickoff_time=now - timedelta(days=11),
                    status="finished",
                    league_name="Premier League",
                    venue="St. James' Park",
                    home_score=0,
                    away_score=2,
                    events=[
                        ProviderMatchEvent(
                            id="evt-res-4",
                            event_type="goal",
                            minute=33,
                            player_name="Kai Havertz",
                            team_name="Arsenal FC",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-sub-2",
                            event_type="substitution",
                            minute=69,
                            player_name="Jorginho (IN) - Thomas Partey (OUT)",
                            team_name="Arsenal FC",
                            event_detail="Midfield tactical change.",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-5",
                            event_type="goal",
                            minute=88,
                            player_name="Declan Rice",
                            team_name="Arsenal FC",
                        ),
                    ],
                )
            )
            results.append(
                ProviderMatch(
                    id="mock-match-res-ars-3",
                    home_team_id="mock-arsenal",
                    home_team_name="Arsenal FC",
                    away_team_id="mock-shakhtar",
                    away_team_name="Shakhtar Donetsk",
                    kickoff_time=now - timedelta(days=18),
                    status="finished",
                    league_name="Champions League",
                    venue="Emirates Stadium",
                    home_score=1,
                    away_score=0,
                    events=[
                        ProviderMatchEvent(
                            id="evt-res-6",
                            event_type="goal",
                            minute=29,
                            player_name="Gabriel Martinelli",
                            team_name="Arsenal FC",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-sub-3",
                            event_type="substitution",
                            minute=72,
                            player_name="Mikel Merino (IN) - Declan Rice (OUT)",
                            team_name="Arsenal FC",
                            event_detail="Midfield rotation.",
                        ),
                    ],
                )
            )
        elif team_id == "mock-barcelona":
            results.append(
                ProviderMatch(
                    id="mock-match-res-2",
                    home_team_id="mock-barcelona",
                    home_team_name="FC Barcelona",
                    away_team_id="mock-bayern",
                    away_team_name="Bayern Munich",
                    kickoff_time=now - timedelta(days=4),
                    status="finished",
                    league_name="Champions League",
                    venue="Montjuïc Stadium",
                    home_score=4,
                    away_score=1,
                    events=[
                        ProviderMatchEvent(
                            id="evt-res-7",
                            event_type="goal",
                            minute=1,
                            player_name="Raphinha",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-8",
                            event_type="goal",
                            minute=36,
                            player_name="Robert Lewandowski",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-9",
                            event_type="goal",
                            minute=45,
                            player_name="Raphinha",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-10",
                            event_type="goal",
                            minute=56,
                            player_name="Raphinha",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-sub-4",
                            event_type="substitution",
                            minute=76,
                            player_name="Frenkie de Jong (IN) - Marc Casadó (OUT)",
                            team_name="FC Barcelona",
                            event_detail="Midfield control substitution.",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-sub-5",
                            event_type="substitution",
                            minute=85,
                            player_name="Ansu Fati (IN) - Raphinha (OUT)",
                            team_name="FC Barcelona",
                            event_detail="Standing ovation for Raphinha after hat-trick.",
                        ),
                    ],
                )
            )
            results.append(
                ProviderMatch(
                    id="mock-match-res-bar-2",
                    home_team_id="mock-realmadrid",
                    home_team_name="Real Madrid CF",
                    away_team_id="mock-barcelona",
                    away_team_name="FC Barcelona",
                    kickoff_time=now - timedelta(days=9),
                    status="finished",
                    league_name="La Liga (El Clásico)",
                    venue="Santiago Bernabéu",
                    home_score=0,
                    away_score=4,
                    events=[
                        ProviderMatchEvent(
                            id="evt-res-11",
                            event_type="goal",
                            minute=54,
                            player_name="Robert Lewandowski",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-12",
                            event_type="goal",
                            minute=56,
                            player_name="Robert Lewandowski",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-13",
                            event_type="goal",
                            minute=77,
                            player_name="Lamine Yamal",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-14",
                            event_type="goal",
                            minute=84,
                            player_name="Raphinha",
                            team_name="FC Barcelona",
                        ),
                    ],
                )
            )
            results.append(
                ProviderMatch(
                    id="mock-match-res-bar-3",
                    home_team_id="mock-barcelona",
                    home_team_name="FC Barcelona",
                    away_team_id="mock-espanyol",
                    away_team_name="RCD Espanyol",
                    kickoff_time=now - timedelta(days=15),
                    status="finished",
                    league_name="La Liga",
                    venue="Montjuïc Stadium",
                    home_score=3,
                    away_score=1,
                    events=[
                        ProviderMatchEvent(
                            id="evt-res-15",
                            event_type="goal",
                            minute=12,
                            player_name="Dani Olmo",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-16",
                            event_type="goal",
                            minute=23,
                            player_name="Raphinha",
                            team_name="FC Barcelona",
                        ),
                        ProviderMatchEvent(
                            id="evt-res-17",
                            event_type="goal",
                            minute=31,
                            player_name="Dani Olmo",
                            team_name="FC Barcelona",
                        ),
                    ],
                )
            )
        else:
            # Dynamic realistic past results with actual club squad goalscorers
            from app.services.team_intelligence import find_club_info
            c_info = find_club_info(team.name)
            squad_xi = c_info["starting_xi"] if (c_info and c_info.get("starting_xi")) else []
            s1 = squad_xi[9]["name"] if len(squad_xi) > 9 else f"{team.name} Striker"
            s2 = squad_xi[7]["name"] if len(squad_xi) > 7 else f"{team.name} Winger"
            s3 = squad_xi[8]["name"] if len(squad_xi) > 8 else f"{team.name} Midfielder"

            opponents = ["Athletic Club", "Metro FC", "Inter City"]
            for idx, opp in enumerate(opponents, 1):
                scorer_a = s1 if idx == 1 else (s2 if idx == 2 else s3)
                scorer_b = s2 if idx == 1 else (s3 if idx == 2 else s1)
                results.append(
                    ProviderMatch(
                        id=f"mock-match-res-{team_id}-{idx}",
                        home_team_id=team_id,
                        home_team_name=team.name,
                        away_team_id=f"mock-past-opp-{idx}",
                        away_team_name=opp,
                        kickoff_time=now - timedelta(days=4 * idx),
                        status="finished",
                        league_name=team.league_name or "League Championship",
                        venue="Home Stadium",
                        home_score=2,
                        away_score=idx - 1,
                        events=[
                            ProviderMatchEvent(
                                id=f"evt-res-gen-{team_id}-{idx}-1",
                                event_type="goal",
                                minute=24,
                                player_name=scorer_a,
                                team_name=team.name,
                                event_detail=f"Clinical finish into the net by {scorer_a}.",
                            ),
                            ProviderMatchEvent(
                                id=f"evt-res-gen-{team_id}-{idx}-sub",
                                event_type="substitution",
                                minute=63,
                                player_name="Tactical Sub (IN) - Starter (OUT)",
                                team_name=team.name,
                                event_detail="Attacking tactical substitution.",
                            ),
                            ProviderMatchEvent(
                                id=f"evt-res-gen-{team_id}-{idx}-2",
                                event_type="goal",
                                minute=76,
                                player_name=scorer_b,
                                team_name=team.name,
                                event_detail=f"Decisive strike by {scorer_b}.",
                            ),
                        ],
                    )
                )

        return results

    def get_live_match_for_team(self, team_id: str) -> ProviderMatch | None:
        """Return currently simulated active live match for the team."""
        if team_id in self._live_matches:
            return self._live_matches[team_id]

        team = self.get_team(team_id)
        if not team:
            return None


        from app.services.team_intelligence import find_club_info
        c_info = find_club_info(team.name)
        squad_xi = c_info["starting_xi"] if (c_info and c_info.get("starting_xi")) else []
        scorer = squad_xi[9]["name"] if len(squad_xi) > 9 else f"{team.name} Star"

        now = datetime.now(timezone.utc)
        opp_name = "Rival Club"
        live_m = ProviderMatch(
            id=f"mock-match-live-{team_id}",
            home_team_id=team_id,
            home_team_name=team.name,
            away_team_id="mock-opp-live",
            away_team_name=opp_name,
            kickoff_time=now - timedelta(minutes=38),
            status="live",
            league_name=team.league_name or "Premier League",
            venue="Club Arena",
            home_score=1,
            away_score=0,
            minute=38,
            events=[
                ProviderMatchEvent(
                    id=f"live-evt-{team_id}-1",
                    event_type="goal",
                    minute=22,
                    player_name=scorer,
                    team_name=team.name,
                    event_detail=f"Clinical strike into the bottom corner by {scorer}.",
                ),
                ProviderMatchEvent(
                    id=f"live-evt-{team_id}-2",
                    event_type="yellow_card",
                    minute=31,
                    player_name="Opponent Midfielder",
                    team_name=opp_name,
                    event_detail="Tactical foul.",
                ),
            ],
            raw_data={"simulated": True},
        )
        self._live_matches[team_id] = live_m
        return live_m

    def get_match_events(self, match_id: str) -> list[ProviderMatchEvent]:
        """Fetch all events for a given match ID."""
        for match in self._live_matches.values():
            if match.id == match_id:
                return match.events

        # Search across all past results
        for t_id in list(self._teams.keys()):
            for m in self.get_team_recent_results(t_id):
                if m.id == match_id:
                    return m.events
        return []


    def set_live_match_event(
        self, team_id: str, new_event: ProviderMatchEvent, home_score: int, away_score: int, minute: int, status: str = "live"
    ) -> ProviderMatch | None:
        """Helper for tests & simulations to push a new event into a live match."""
        match = self._live_matches.get(team_id)
        if not match:
            return None
        match.events.append(new_event)
        match.home_score = home_score
        match.away_score = away_score
        match.minute = minute
        match.status = status
        return match

    def test_connection(self) -> dict[str, Any]:
        """Verify simulator status."""
        return {
            "status": "ok",
            "provider": "mock",
            "message": "Offline Football Match Simulator is active and ready.",
        }


# Provider singleton for fallback / mock usage
provider: FootballDataProvider = MockFootballDataProvider()


def _is_usable_key(key: str | None) -> bool:
    """Validate that an API key is not empty, whitespace, or a dummy placeholder."""
    if not key or not isinstance(key, str):
        return False
    k = key.strip()
    if not k:
        return False
    lower = k.lower()
    if lower.startswith("your_") or "change-me" in lower or lower == "none" or lower == "placeholder":
        return False
    return True


def resolve_football_provider(
    workspace_key: str | None = None,
    workspace_provider: str | None = None,
    user_sportapi_key: str | None = None,
    user_football_data_key: str | None = None,
    user_api_sports_key: str | None = None,
) -> FootballDataProvider:
    """Resolve the appropriate football data provider based on user account, workspace, or global configuration."""
    from app.core.config import settings

    # 1. User account keys have top priority (configured at registration or user profile)
    if _is_usable_key(user_sportapi_key):
        from app.providers.sportapi_provider import SportApiProvider
        return SportApiProvider(api_key=user_sportapi_key)

    if _is_usable_key(user_football_data_key):
        from app.providers.football_data_org import FootballDataOrgProvider
        return FootballDataOrgProvider(api_key=user_football_data_key)

    if _is_usable_key(user_api_sports_key):
        from app.providers.api_sports_provider import ApiSportsProvider
        return ApiSportsProvider(api_key=user_api_sports_key)

    # 2. Workspace-specific configuration (if set and valid)
    target_provider = (workspace_provider or settings.FOOTBALL_PROVIDER or "auto").strip().lower()
    if _is_usable_key(workspace_key):
        w_key = workspace_key.strip()
        if w_key.startswith("sk_live_") or w_key.startswith("sk_test_") or target_provider in ("sportapi", "sportapi.ai"):
            from app.providers.sportapi_provider import SportApiProvider
            return SportApiProvider(api_key=w_key)
        elif target_provider in ("football-data", "football-data.org") or w_key.startswith("fd_"):
            from app.providers.football_data_org import FootballDataOrgProvider
            return FootballDataOrgProvider(api_key=w_key)
        elif target_provider in ("api-sports", "api-football"):
            from app.providers.api_sports_provider import ApiSportsProvider
            return ApiSportsProvider(api_key=w_key)

    # 3. Global environment settings
    if _is_usable_key(settings.SPORTAPI_KEY):
        from app.providers.sportapi_provider import SportApiProvider
        return SportApiProvider(api_key=settings.SPORTAPI_KEY)

    if _is_usable_key(settings.FOOTBALL_DATA_API_KEY) and target_provider in ("auto", "football-data", "football-data.org"):
        from app.providers.football_data_org import FootballDataOrgProvider
        return FootballDataOrgProvider(api_key=settings.FOOTBALL_DATA_API_KEY)

    api_sports_key = settings.API_SPORTS_KEY or settings.API_FOOTBALL_KEY
    if _is_usable_key(api_sports_key) and target_provider in ("auto", "api-sports", "api-football"):
        from app.providers.api_sports_provider import ApiSportsProvider
        return ApiSportsProvider(api_key=api_sports_key)

    return provider


def get_football_provider(workspace: Any = None, user: Any = None) -> FootballDataProvider:
    """Dependency provider function for FastAPI routes and services.

    Accepts optional workspace and user models to load credentials.
    """
    user_sportapi_key = getattr(user, "sportapi_key", None) if user else None
    user_football_data_key = getattr(user, "football_data_key", None) if user else None
    user_api_sports_key = getattr(user, "api_sports_key", None) if user else None
    workspace_key = getattr(workspace, "football_api_key", None) if workspace else None
    workspace_provider = getattr(workspace, "football_provider", None) if workspace else None

    # If workspace has user relation or user_id and user was not passed, resolve user if available
    if not user_sportapi_key and not user_football_data_key and not user_api_sports_key and workspace and hasattr(workspace, "user"):
        ws_user = getattr(workspace, "user", None)
        if ws_user:
            user_sportapi_key = getattr(ws_user, "sportapi_key", None)
            user_football_data_key = getattr(ws_user, "football_data_key", None)
            user_api_sports_key = getattr(ws_user, "api_sports_key", None)

    return resolve_football_provider(
        workspace_key=workspace_key,
        workspace_provider=workspace_provider,
        user_sportapi_key=user_sportapi_key,
        user_football_data_key=user_football_data_key,
        user_api_sports_key=user_api_sports_key,
    )


