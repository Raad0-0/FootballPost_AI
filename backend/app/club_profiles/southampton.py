"""Southampton FC Club Profile (Phase 1 Reference Club)."""

from app.club_profiles.base import ClubProfile

SOUTHAMPTON_PROFILE = ClubProfile(
    workspace_name="Southampton FC Page",
    club_name="Southampton FC",
    short_name="Southampton",
    nickname="Saints",
    hashtags=["#SaintsFC", "#SouthamptonFC", "#Championship"],
    emojis="🔴⚪",
    league="Championship",
    stadium="St Mary's Stadium",
    manager="Russell Martin",
    formation="4-3-3",
    primary_team_provider="football_data_org",
    primary_team_id="340",
    stats_provider="api_sports",
    stats_team_id="41",
    news_keywords=[
        "Southampton FC",
        "Southampton",
        "Saints FC",
        "St Mary's",
        "Russell Martin",
        "Adam Armstrong",
        "Tyler Dibling",
        "Cameron Archer",
        "Aaron Ramsdale",
        "Kyle Walker-Peters",
        "Flynn Downes",
        "Taylor Harwood-Bellis",
        "Mateus Fernandes",
        "Saints",
    ],
    official_news_url="https://www.southamptonfc.com/en/news/latest-news",
    rss_feeds=[
        # Priority 1: Official Club News
        {
            "name": "Southampton FC Official",
            "url": "https://www.southamptonfc.com/en/news/latest-news",
            "tier": "official",
        },
        # Priority 2: Google News RSS & Verified Press
        {
            "name": "Google News Transfers",
            "url": "https://news.google.com/rss/search?q=%22Southampton%20FC%22+transfer&hl=en-GB&gl=GB&ceid=GB:en",
            "tier": "press",
        },
        {
            "name": "Google News Injuries",
            "url": "https://news.google.com/rss/search?q=%22Southampton%22+injury+football&hl=en-GB&gl=GB&ceid=GB:en",
            "tier": "press",
        },
        {
            "name": "Google News Official",
            "url": "https://news.google.com/rss/search?q=%22Southampton%20FC%22+official&hl=en-GB&gl=GB&ceid=GB:en",
            "tier": "press",
        },
        {
            "name": "BBC Sport Southampton",
            "url": "https://feeds.bbci.co.uk/sport/football/teams/southampton/rss.xml",
            "tier": "press",
        },
        {
            "name": "Southern Daily Echo",
            "url": "https://www.dailyecho.co.uk/sport/saints/rss/",
            "tier": "press",
        },
        # Priority 3: Southampton Fan Coverage & Aggregators (Marked as rumor/fan)
        {
            "name": "NewsNow Southampton",
            "url": "https://www.newsnow.co.uk/h/Sport/Football/Championship/Southampton/rss",
            "tier": "rumor",
        },
    ],
    starting_xi=[],
    bench=[],
    tactical_notes="Official tactical formation and team news drop before kickoff from verified club feeds.",
)
