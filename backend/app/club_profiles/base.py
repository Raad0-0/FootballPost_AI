"""Base data model for club configuration profiles.

Allows ClubPost to be configured for any club without hardcoding club logic.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ClubProfile:
    """Represents a football club's identity, data sources, and voice configuration."""

    workspace_name: str
    club_name: str
    short_name: str
    nickname: str
    hashtags: list[str]
    emojis: str
    league: str
    stadium: str
    manager: str
    formation: str
    primary_team_provider: str
    primary_team_id: str
    stats_provider: str
    stats_team_id: str
    news_keywords: list[str]
    official_news_url: str | None = None
    rss_feeds: list[dict[str, str]] = field(default_factory=list)
    starting_xi: list[dict[str, Any]] = field(default_factory=list)
    bench: list[str] = field(default_factory=list)
    tactical_notes: str = ""
