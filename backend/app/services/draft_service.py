"""Template-based post draft generator.

Generates strictly factual social media post drafts based only on verified match data.
Enforces deduplication to prevent repeated drafts for the same match events.
"""

from sqlalchemy.orm import Session

from app.db.models import Match, MatchEvent, PostDraft
from app.providers.base import ProviderMatch, ProviderMatchEvent


def _ordinal_suffix(m: int) -> str:
    try:
        val = int(m)
        if 11 <= (val % 100) <= 13:
            return f"{val}th"
        return f"{val}" + {1: "st", 2: "nd", 3: "rd"}.get(val % 10, "th")
    except Exception:
        return f"{m}th"


def generate_goal_draft(
    home_team: str,
    away_team: str,
    home_score: int,
    away_score: int,
    player_name: str,
    team_name: str,
    minute: int,
) -> str:
    """Generate a factual goal announcement draft."""
    score_line = f"{home_team} {home_score}-{away_score} {away_team}"
    ord_min = _ordinal_suffix(minute)

    # Determine context: lead or level
    if home_score == away_score:
        action = f"{player_name} levels the score for {team_name} in the {ord_min} minute."
    else:
        leading_team = home_team if home_score > away_score else away_team
        if team_name.lower() in leading_team.lower() or leading_team.lower() in team_name.lower():
            action = f"{player_name} puts {team_name} ahead in the {ord_min} minute."
        else:
            action = f"{player_name} scores for {team_name} in the {ord_min} minute."

    return (
        f"⚽ GOAL!\n\n"
        f"{action}\n\n"
        f"{score_line}."
    )


def generate_red_card_draft(
    player_name: str,
    team_name: str,
    minute: int,
) -> str:
    """Generate a factual red card dismissal draft."""
    player_part = f" ({player_name})" if player_name else ""
    ord_min = _ordinal_suffix(minute)
    return (
        f"🟥 Red Card!\n\n"
        f"{team_name} are down to 10 men after a dismissal in the {ord_min} minute{player_part}.\n\n"
        f"Big moment in the match."
    )


def generate_substitution_draft(
    player_name: str,
    team_name: str,
    minute: int,
    event_detail: str | None = None,
) -> str:
    """Generate a factual substitution draft."""
    detail_line = f"\n{event_detail}" if event_detail else ""
    return (
        f"🔄 Substitution ({minute}’)\n\n"
        f"{team_name}: {player_name}{detail_line}\n\n"
        f"Tactical change on the pitch."
    )


def generate_injury_draft(
    player_name: str,
    team_name: str,
    minute: int,
    event_detail: str | None = None,
) -> str:
    """Generate a factual injury-forced substitution or injury concern draft."""
    detail_str = str(event_detail or "")
    injured_player = ""
    if "off:" in detail_str.lower():
        after_off = detail_str.split("Off:", 1)[1] if "Off:" in detail_str else detail_str.split("off:", 1)[1]
        injured_player = after_off.split("because of", 1)[0].strip()
    elif "because of an injury" in detail_str.lower():
        injured_player = detail_str.split("because of an injury")[0].strip()

    if injured_player and injured_player.lower() != player_name.lower():
        action_line = f"{injured_player} is forced off through injury, replaced by {player_name}."
    else:
        action_line = f"{player_name} is forced off after suffering an injury."

    return (
        f"🚨 Injury Concern ({minute}’)\n\n"
        f"{team_name}: {action_line}\n\n"
        f"Hoping it's nothing serious. Wishing a speedy recovery."
    )


def generate_halftime_draft(
    home_team: str,
    away_team: str,
    home_score: int,
    away_score: int,
    events: list[MatchEvent] | None = None,
) -> str:
    """Generate a half-time summary draft based strictly on events up to the half-time marker."""
    score_line = f"Half-Time: {home_team} {home_score}-{away_score} {away_team}"

    if home_score > away_score:
        summary = f"{home_team} lead at the break."
    elif away_score > home_score:
        summary = f"{away_team} lead at the break."
    else:
        summary = "All square at the interval after an intense first half."

    all_evs = events or []
    # Find half-time marker index if present
    ht_idx = next((i for i, e in enumerate(all_evs) if e.event_type == "halftime"), -1)
    if ht_idx != -1:
        first_half_evs = all_evs[:ht_idx]
    else:
        first_half_evs = [e for e in all_evs if (e.minute or 0) <= 45]

    # Highlight first-half goals
    goal_lines: list[str] = []
    for ev in first_half_evs:
        if ev.event_type == "goal":
            min_str = f"{ev.minute}’" if ev.minute else ""
            goal_lines.append(f"- ⚽ {ev.player_name or 'Goal'} {min_str} ({ev.team_name or ''})")

    details = "\n".join(goal_lines) if goal_lines else ""
    if details:
        body = f"{summary}\n\nFirst-Half Goals:\n{details}"
    else:
        body = summary

    return f"⏱️ {score_line}\n\n{body}\n\nSecond half coming up."


def generate_fulltime_draft(
    home_team: str,
    away_team: str,
    home_score: int,
    away_score: int,
    events: list[MatchEvent] | None = None,
) -> str:
    """Generate a full-time summary draft highlighting outcome and events from the half-time marker to full-time."""
    score_line = f"Full-Time: {home_team} {home_score}-{away_score} {away_team}"

    if home_score > away_score:
        summary = f"{home_team} take all three points after a strong performance."
    elif away_score > home_score:
        summary = f"{away_team} claim victory on the road."
    else:
        summary = "Points shared after a hard-fought draw."

    all_evs = events or []
    ht_idx = next((i for i, e in enumerate(all_evs) if e.event_type == "halftime"), -1)
    ft_idx = next((i for i, e in enumerate(all_evs) if e.event_type == "fulltime"), -1)

    if ht_idx != -1:
        end_idx = ft_idx if ft_idx != -1 else len(all_evs)
        second_half_evs = all_evs[ht_idx + 1:end_idx]
    else:
        second_half_evs = [e for e in all_evs if (e.minute or 0) > 45]

    all_goals: list[str] = []
    second_half_moments: list[str] = []

    for ev in all_evs:
        if ev.event_type == "goal":
            min_str = f"{ev.minute}’" if ev.minute else ""
            all_goals.append(f"- ⚽ {ev.player_name or 'Goal'} {min_str} ({ev.team_name or ''})")

    for ev in second_half_evs:
        min_str = f"{ev.minute}’" if ev.minute else ""
        if ev.event_type == "red_card":
            second_half_moments.append(f"- 🟥 Dismissal: {ev.player_name} {min_str}")
        elif ev.event_type == "injury":
            second_half_moments.append(f"- 🚨 Injury forced off: {ev.player_name} {min_str}")
        elif ev.event_type == "substitution":
            second_half_moments.append(f"- 🔄 Sub: {ev.player_name} {min_str} {ev.event_detail or ''}".strip())

    goals_section = "\n".join(all_goals) if all_goals else "No goals recorded."
    sh_section = f"\n\nDecisive Second-Half Action:\n" + "\n".join(second_half_moments[:3]) if second_half_moments else ""

    return (
        f"🏁 {score_line}\n\n"
        f"{summary}\n\n"
        f"Goals:\n"
        f"{goals_section}"
        f"{sh_section}\n\n"
        f"Thank you to all supporters for backing the boys until the final whistle!"
    )


def generate_fixture_draft(
    home_team: str,
    away_team: str,
    kickoff_str: str,
    league_name: str | None = None,
    venue: str | None = None,
) -> str:
    """Generate an upcoming match fixture preview draft."""
    comp = f" in the {league_name}" if league_name else ""
    venue_line = f"\nVenue: {venue}" if venue else ""
    return (
        f"⚽ Matchday!\n\n"
        f"{home_team} face {away_team}{comp}.\n\n"
        f"Kickoff: {kickoff_str}{venue_line}"
    )


def create_draft_if_not_exists(
    db: Session,
    workspace_id: int,
    match_id: int | None,
    post_type: str,
    content: str,
    dedup_key: str | None = None,
) -> PostDraft | None:
    """Check if a draft with identical content or type already exists for this match in this workspace.

    If not, create and return it.
    """
    query = db.query(PostDraft).filter(
        PostDraft.workspace_id == workspace_id,
        PostDraft.post_type == post_type,
    )
    if match_id is not None:
        query = query.filter(PostDraft.match_id == match_id)

    # For HT and FT, only allow 1 per match
    if post_type in ("halftime", "fulltime") and match_id is not None:
        existing = query.first()
        if existing:
            return None

    # For goal/card, check exact content or minute matching
    existing_all = query.all()
    for d in existing_all:
        if d.content.strip() == content.strip():
            return None

    new_draft = PostDraft(
        workspace_id=workspace_id,
        match_id=match_id,
        post_type=post_type,
        content=content.strip(),
        status="new",
    )
    db.add(new_draft)
    db.commit()
    db.refresh(new_draft)
    return new_draft

