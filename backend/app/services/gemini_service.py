"""Google Gemini AI integration service for generating football club post drafts.

Features:
- Single request produces 3 distinct variations (Short, Story, Discussion/Comment-magnet).
- Supports tones: Hype, Banter, Professional.
- Supports languages: English, Banglish (Bengali transliteration), Bengali (বাংলা).
- Appends workspace default hashtags deterministically (saves Gemini tokens & ensures consistency).
- Clean fallback to template generator if no API key is provided or if network fails.
"""

import json
import logging
from typing import Any
import httpx

from app.core.config import settings

logger = logging.getLogger("clubpost.gemini")

GEMINI_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3-flash-preview",
    "gemini-flash-latest",
]


def _format_hashtags(hashtags: str | None) -> str:
    """Format hashtags to append cleanly with double newline if present."""
    if not hashtags or not hashtags.strip():
        return ""
    tags = hashtags.strip()
    return f"\n\n{tags}"


def _ordinal(n: Any) -> str:
    """Return ordinal representation of integer or string (e.g. 1st, 2nd, 3rd, 24th)."""
    try:
        val = int(str(n).replace("'", "").strip())
        if 11 <= (val % 100) <= 13:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(val % 10, "th")
        return f"{val}{suffix}"
    except Exception:
        return f"{n}th"


def _get_fallback_variations(
    context_type: str,
    context_data: dict[str, Any],
    tone: str,
    language: str,
    default_hashtags: str | None,
) -> dict[str, str]:
    """Graceful deterministic template fallback matching club voice if Gemini API is unavailable."""
    target_club = context_data.get("club") or context_data.get("team") or "Club"
    opponent = context_data.get("opponent") or context_data.get("away_team") or "Opponent"
    minute = context_data.get("minute", "")
    ord_min = _ordinal(minute)
    player = context_data.get("player") or context_data.get("player_name") or "Player"
    raw_score = str(context_data.get("score") or f"{context_data.get('home_score', 0)}-{context_data.get('away_score', 0)}")
    clean_score = raw_score.split("(")[0].strip() if "(" in raw_score else raw_score
    score = clean_score
    headline = context_data.get("headline", "")
    venue = context_data.get("venue") or "Stadium"
    is_home = context_data.get("is_home", True)
    tag_suffix = _format_hashtags(default_hashtags)

    # Outcome evaluation from our club's perspective
    our_goals = None
    opp_goals = None
    score_nums = [int(p) for p in clean_score.replace("-", " ").split() if p.isdigit()]
    if len(score_nums) >= 2:
        our_goals = score_nums[0] if is_home else score_nums[1]
        opp_goals = score_nums[1] if is_home else score_nums[0]

    won = our_goals is not None and our_goals > opp_goals
    drew = our_goals is not None and our_goals == opp_goals
    lost = our_goals is not None and our_goals < opp_goals

    from app.services.team_intelligence import find_club_info
    c_info = find_club_info(target_club)
    team = (c_info.get("name") if c_info else None) or target_club

    # Resolve club nickname and emojis dynamically
    team_low = team.lower()
    if "wolves" in team_low or "wolverhampton" in team_low:
        nick = "Wolves"
        emojis = "🐺💛🖤"
        if venue == "Stadium":
            venue = "Molineux"
    elif "southampton" in team_low:
        nick = "Saints"
        emojis = "🔴⚪"
        if venue == "Stadium":
            venue = "St Mary's Stadium"
    elif "wrexham" in team_low:
        nick = "Red Dragons"
        emojis = "🐉🔴"
        if venue == "Stadium":
            venue = "Racecourse Ground"
    elif "arsenal" in team_low:
        nick = "Gunners"
        emojis = "🔴⚪"
    elif "chelsea" in team_low:
        nick = "Blues"
        emojis = "🔵⚪"
    elif "liverpool" in team_low:
        nick = "Reds"
        emojis = "🔴"
    elif "manchester city" in team_low or "man city" in team_low:
        nick = "City"
        emojis = "🩵"
    elif "manchester united" in team_low or "man united" in team_low:
        nick = "Red Devils"
        emojis = "🔴👹"
    elif "barcelona" in team_low:
        nick = "Barça"
        emojis = "🔵🔴"
    elif "real madrid" in team_low:
        nick = "Madridistas"
        emojis = "⚪👑"
    else:
        nick = team.replace(" FC", "").replace(" AFC", "").replace(" CF", "").strip()
        emojis = "⚽🔥"

    if context_type == "fixture":
        short = f"⚽ Matchday, {nick}! {team} face {opponent}. Kickoff approaching. Let's get behind the boys! {emojis}"
        story = f"⚽ Matchday, {nick}!\n\n{team} prepare to face {opponent} at {venue}.\n\nTime to stand together and make our voices heard. Up the {nick}! {emojis}"
        discussion = f"Matchday is here! {team} vs {opponent}.\n\nWhat is your score prediction for today's clash, {nick} fans? Drop them below! 👇"

    elif context_type == "goal":
        if tone == "banter":
            short = f"And that's how it's done! {player} scores in the {minute}'! {score}. Enjoying the view? 👀"
            story = f"Silence in the away end! {player} puts {team} ahead in the {ord_min} minute! Score: {score}.\n\nOther teams spend millions, we just produce magic. Have a great evening! 🍿"
            discussion = f"GOAL! {player} in the {minute}' ({score})! What a moment!\n\nRate that finish out of 10 in the comments below! 👇"
        elif tone == "professional":
            short = f"GOAL: {team} {score} {opponent}. {player} ({minute}')."
            story = f"GOAL! {team} take the lead through {player} in the {ord_min} minute.\n\nCurrent scoreline: {team} {score} {opponent}."
            discussion = f"{team} {score} {opponent} after {player}'s goal in the {ord_min} minute.\n\nHow do you assess our performance so far? Let us know your thoughts."
        else:  # hype
            short = f"⚽ GOAL, {nick.upper()}! {player} puts {team} ahead in the {minute}'! {score}! {emojis}"
            story = f"⚽ GOAL, {nick.upper()}!\n\n{player} puts {team} ahead in the {ord_min} minute!\n\n{score}\n\n{venue} is bouncing! Up the {nick}! {emojis}"
            discussion = f"⚽ GOAL! {player} makes it {score} in the {ord_min} minute!\n\nIs he currently the most in-form player in the squad? Drop your thoughts below! 🔥"

    elif context_type == "halftime":
        km_summary = (
            context_data.get("key_moments_summary")
            or context_data.get("first_half_events")
            or context_data.get("events")
            or ""
        )
        goals = context_data.get("goals")
        goals_part = f" (Goals: {goals})" if goals and goals != "None" else ""
        km_bullet_block = f"\n\nFirst-Half Key Moments:\n{km_summary}" if km_summary and "No major" not in km_summary else ""

        if tone == "banter":
            short = f"Half-Time: {team} {score} {opponent}!{goals_part} Controlling the contest. 45 more minutes to finish them off! ☕"
            story = (
                f"Half-Time: {team} {score} {opponent}!\n\n"
                f"Whistle blows on an intense opening 45 minutes.{km_bullet_block}\n\n"
                f"Opponents had plenty to say before kickoff, but they're chasing shadows out there. Let's finish the job! 🍿"
            )
            discussion = (
                f"Half-Time: {team} {score} {opponent}!{km_bullet_block}\n\n"
                f"Which first-half incident was the biggest turning point so far? Let's hear your thoughts below! 👇"
            )
        elif tone == "professional":
            short = f"Half-Time: {team} {score} {opponent}.{goals_part}"
            story = (
                f"Half-Time: {team} {score} {opponent}.\n\n"
                f"The referee brings an eventful opening 45 minutes to a close with {team} leading.{km_bullet_block}\n\n"
                f"Second half action to follow shortly."
            )
            discussion = (
                f"Half-Time at {venue}: {team} {score} {opponent}.{km_bullet_block}\n\n"
                f"What tactical adjustments should the coaching staff implement for the second half?"
            )
        else:  # hype
            key_summary_inline = f" Eventful opening 45 with {goals} leading the way!" if goals and goals != "None" else ""
            short = f"⏱️ HALF-TIME: {team} {score} {opponent}!{key_summary_inline} Big second half ahead to secure all 3 points! 🔥"
            story = (
                f"⏱️ HALF-TIME BREAK!\n\n"
                f"{team} {score} {opponent}\n\n"
                f"An intense, high-stakes first half comes to an end! Here is how the opening 45 minutes unfolded:{km_bullet_block}\n\n"
                f"The {nick} are fighting for every single ball. Let's keep this momentum going right into the second half! UP THE {nick.upper()}! {emojis}"
            )
            discussion = (
                f"⏱️ HALF-TIME REPORT: {team} {score} {opponent}!{km_bullet_block}\n\n"
                f"Who was your player of the first half, {nick} fans? Drop your ratings and reactions below! 👇🔥"
            )

    elif context_type == "fulltime":
        later = context_data.get("later_key_moments") or context_data.get("second_half_events") or ""
        later_line = f"\n\nDecisive 2nd-half action: {later}" if later and later != "Defended the result in the second half." else ""
        if tone == "banter":
            short = f"FULL-TIME: {score}. Normal service resumed. Sleep well, rival fans! 👋😴"
            story = f"Full-Time: {score}! That's three points safely tucked away.{later_line}\n\nAlways sweet taking all the points when rivals were talking so much before kickoff. Enjoy your weekend! 🍿"
            discussion = f"Full-Time: {score} victory!{later_line}\n\nWho took the biggest loss today: the referee or the rival fans in our mentions? Let's discuss 👇"
        elif tone == "professional":
            short = f"FULL-TIME: {team} {score} {opponent}."
            story = f"Full-Time: {team} {score} {opponent}.{later_line}\n\nA resilient display earns all three points. Thank you to all the fans for your fantastic support."
            discussion = f"Full-Time: {team} {score} {opponent}.{later_line}\n\nWho is your Man of the Match from today's encounter?"
        else:  # hype
            short = f"FULL-TIME! THREE POINTS ARE OURS! {score}! Up the {nick}! {emojis}"
            story = f"Full-Time: {score}\n\nThree points on the road for the {nick}! 💪{later_line}\n\nResilience, commitment, and pure heart from the boys. Up the {nick}! {emojis}"
            discussion = f"FULL-TIME: {score} WIN! 🏆{later_line}\n\nDrop your Man of the Match in the comments, {nick} fans! Who was your standout player? ⚽👇"

    elif context_type in ("news", "transfer", "transfer_rumour", "rumour"):
        src = context_data.get("source") or "reports"
        short = f"📢 TRANSFER RUMOUR: {headline[:100]}"
        story = f"📢 TRANSFER RUMOUR\n\nAccording to {src}, {headline}.\n\n{context_data.get('summary', '')}\n\nThis is not an official club announcement."
        discussion = f"📢 TRANSFER RUMOUR\n\nAccording to {src}, {headline[:120]}.\n\nThis is not an official club announcement.\n\nWould you like to see this move happen, {nick} fans? Let us know below! 👇"

    elif context_type in ("injury", "injury_substitution"):
        detail = context_data.get("detail") or context_data.get("event_detail") or ""
        # Extract injured player if detail has "Off: Keven Schlotterbeck because of an injury"
        injured_player = ""
        detail_low = str(detail).lower()
        if "off:" in detail_low:
            after_off = detail.split("Off:", 1)[1] if "Off:" in detail else detail.split("off:", 1)[1]
            injured_player = after_off.split("because of", 1)[0].strip()
        elif "because of an injury" in detail_low:
            injured_player = detail.split("because of an injury")[0].strip()

        if injured_player and injured_player.lower() != player.lower():
            injured_text = injured_player
            incoming_player = player
        else:
            injured_text = player
            incoming_player = context_data.get("substitute") or ""

        if tone == "banter":
            sub_part = f" {incoming_player} enters the battle." if incoming_player else ""
            short = f"🚨 Early blow for {team}! {injured_text} forced off in the {minute}'!{sub_part} Stay strong! 💪"
            sub_story = f"\n\n{incoming_player} enters the fray." if incoming_player else ""
            story = (
                f"🚨 FORCED SUBSTITUTION in the {ord_min} minute!\n\n"
                f"{team} suffer an unexpected blow as {injured_text} cannot continue.{sub_story}\n\n"
                f"Time to dig deep and rally together! {emojis}"
            )
            disc_sub = f", {incoming_player} on" if incoming_player else ""
            discussion = (
                f"🚨 Injury forced change in the {minute}': {injured_text} off{disc_sub}.\n\n"
                f"How big of a blow is this to our setup today, {nick} fans? Let's hear your thoughts below! 👇"
            )
        elif tone == "professional":
            sub_part = f", replaced by {incoming_player}" if incoming_player else ""
            short = f"🚨 Injury: {team} ({minute}'). {injured_text} forced off{sub_part}."
            sub_story = f" and is replaced by {incoming_player}" if incoming_player else ""
            story = (
                f"🚨 Forced substitution for {team} in the {ord_min} minute.\n\n"
                f"{injured_text} is unable to continue through injury{sub_story}."
            )
            discussion = (
                f"🚨 Early injury change for {team} ({minute}'): {injured_text} forced off{sub_part}.\n\n"
                f"How do you expect this adjustment to impact our tactical shape for the rest of the match?"
            )
        else:  # hype
            sub_part = f" with {incoming_player} coming on" if incoming_player else ""
            short = f"🚨 Injury concern for {team}! {injured_text} forced off in the {minute}'{sub_part}. Wishing a speedy recovery! {emojis}"
            sub_story = f"\n\n{incoming_player} takes their place." if incoming_player else ""
            story = (
                f"🚨 INJURY BLOW at {venue}.\n\n"
                f"{injured_text} is forced off the pitch in the {ord_min} minute after suffering an early knock.{sub_story}\n\n"
                f"We are all right behind you, {injured_text}! Speedy recovery! Up the {nick}! {emojis}"
            )
            disc_sub = f", {incoming_player} takes the pitch" if incoming_player else ""
            discussion = (
                f"🚨 Early injury concern ({minute}'): {injured_text} forced off{disc_sub}.\n\n"
                f"Send your well wishes to {injured_text} and drop your thoughts on this early change! 👇"
            )

    elif context_type in ("substitution", "sub"):
        detail = context_data.get("detail") or context_data.get("event_detail") or ""
        detail_text = f" ({detail})" if detail else ""
        if tone == "banter":
            short = f"🔄 Fresh legs! {player} enters the fray in the {minute}'! Let's shake things up! 👀"
            story = f"🔄 TACTICAL SHAKEUP in the {ord_min} minute!\n\n{team} make a change: {player}{detail_text}.\n\nTime to turn up the heat! 🔥"
            discussion = f"🔄 SUB in the {minute}': {player}.\n\nGreat substitution or wrong tactical call? Let us know what you think below! 👇"
        elif tone == "professional":
            short = f"🔄 Substitution: {team} ({minute}'). {player}."
            story = f"🔄 Substitution for {team} in the {ord_min} minute.\n\n{player} takes the pitch{detail_text}."
            discussion = f"🔄 Tactical switch for {team} in the {ord_min} minute: {player}.\n\nHow do you rate this change?"
        else:  # hype
            short = f"🔄 SUB: {player} is on in the {minute}'! Let's go {nick}! ⚡"
            story = f"🔄 TACTICAL CHANGE! In the {ord_min} minute, {player} comes onto the pitch for {team}!\n\nBig impact incoming! Up the {nick}! {emojis}"
            discussion = f"🔄 SUBSTITUTION: {player} introduced in the {minute}'!\n\nCan he make the difference? Drop your expectations below! 👇"

    elif context_type == "lineup":
        formation = context_data.get("formation", profile.formation)
        starting_xi = context_data.get("starting_xi", "")
        bench = context_data.get("bench", "")
        changes = context_data.get("changes", "")

        changes_note = f"\nKey changes: {changes}" if changes else ""

        if tone == "banter":
            short = f"📋 LINEUP IS IN! {team} playing {formation}. Opponents, beware! 🔥"
            story = f"📋 TEAM NEWS!\n\n{team} line up in a {formation} shape:\n{starting_xi}\n\nBench: {bench}{changes_note}\n\nTime to show them how football is played! 🍿"
            discussion = f"🚨 TODAY'S STARTING XI ({formation}) is out!\n\nWho scored the biggest win making this XI, and who got done dirty? Debate in the comments! 👇"
        elif tone == "professional":
            short = f"📋 Lineup Announcement: {team} vs {opponent} ({formation})."
            story = f"📋 Starting XI confirmed for {team} vs {opponent} ({formation}):\n\n{starting_xi}\n\nSubstitutes: {bench}{changes_note}"
            discussion = f"Confirmed Starting XI for {team} vs {opponent} ({formation}).\n\nWhat are your thoughts on today's team selection?"
        else:  # hype
            short = f"📋 TEAM NEWS IS HERE! Your {nick} starting XI for today! Let's go! {emojis}"
            story = f"📋 HERE IS YOUR STARTING XI!\n\n{team} ({formation}):\n{starting_xi}\n\nBench: {bench}{changes_note}\n\nLet's get behind the boys at {venue}! Up the {nick}! {emojis}"
            discussion = f"📋 YOUR {nick.upper()} STARTING XI!\n\nHappy with the lineup today? What changes would you have made? Drop your comments below! 🔥"

    elif context_type in ("analysis", "full_analysis"):
        ht_moments = context_data.get("halftime_key_moments", "")
        ft_moments = context_data.get("fulltime_second_half_moments", "")
        all_moments = context_data.get("all_key_moments", "")
        motm = context_data.get("man_of_the_match", "Key Performer")

        # Authentic stats block strictly if genuinely present
        stats = context_data.get("stats") or context_data.get("key_stats")
        stats_lines = []
        if stats and isinstance(stats, dict):
            for k, v in stats.items():
                if v and v != "0 - 0":
                    label = k.replace("_", " ").title()
                    stats_lines.append(f"- {label}: {v}")
        stats_block = f"\n\nMatch Statistics:\n" + "\n".join(stats_lines) if stats_lines else ""

        ht_block = f"\n\nFirst-Half Action:\n{ht_moments}" if ht_moments and "No major" not in ht_moments else ""
        ft_block = f"\n\nSecond-Half Key Moments:\n{ft_moments}" if ft_moments and "No major" not in ft_moments else ""

        match_label = f"{team} {clean_score} {opponent}" if is_home else f"{opponent} {clean_score} {team}"

        if tone == "banter":
            if won:
                short = f"📊 Full-Time Reality Check: {match_label}! From the first whistle to the last, outfought and outclassed. Sleep well, rival fans! 🍿"
                story = (
                    f"📊 FULL-TIME TACTICAL BREAKDOWN:\n\n"
                    f"Final Score: {match_label}\n"
                    f"Key Performer: {motm} 🌟"
                    f"{ht_block}"
                    f"{ft_block}"
                    f"{stats_block}\n\n"
                    f"Rival supporters were vocal before kickoff, but silent for 90 minutes. Enjoy the journey home! 👋"
                )
            elif drew:
                short = f"📊 Full-Time: {match_label}. Points shared after a hard-fought contest. Rivals celebrating a draw! 👀🍿"
                story = (
                    f"📊 FULL MATCH DEBATE: {match_label}\n\n"
                    f"Evenly matched battle across both halves."
                    f"{ht_block}"
                    f"{ft_block}"
                    f"{stats_block}\n\n"
                    f"A point gained. We move on! 💪"
                )
            else:
                short = f"Full-Time: {match_label}. A tough one to take on the road. We dust ourselves down and come back stronger! 👊"
                story = (
                    f"📊 FULL-TIME REVIEW: {match_label}\n\n"
                    f"Decisive moments went against us today."
                    f"{ht_block}"
                    f"{ft_block}"
                    f"{stats_block}\n\n"
                    f"Heads held high, we go again next week! {emojis}"
                )
            discussion = (
                f"📊 FULL MATCH DEBATE: {match_label}!\n"
                f"{ht_block}"
                f"{ft_block}"
                f"{stats_block}\n\n"
                f"Was {motm} the difference-maker, or who was your unsung hero today? Let's discuss below! 👇"
            )
        elif tone == "professional":
            short = f"📊 Post-Match Tactical Review: {match_label}. Key Performer: {motm}."
            story = (
                f"📊 Full Match Tactical Analysis: {match_label}.\n\n"
                f"A comprehensive encounter featuring decisive adjustments across both halves."
                f"{ht_block}"
                f"{ft_block}"
                f"{stats_block}\n\n"
                f"Standout Contributor: {motm}."
            )
            discussion = (
                f"📊 Tactical Review: {match_label}.\n"
                f"{ht_block}"
                f"{ft_block}"
                f"{stats_block}\n\n"
                f"How would you evaluate the squad's tactical execution across both halves?"
            )
        else:  # hype
            if won:
                short = f"📊 FULL MATCH BREAKDOWN! {match_label}! WHAT AN INCREDIBLE WIN FOR THE {nick.upper()}! 🔥"
                story = (
                    f"📊 POST-MATCH TACTICAL REVIEW!\n\n"
                    f"{match_label}\n\n"
                    f"90 minutes of sheer determination, passion, and tactical execution! Here is how the contest unfolded across both halves:"
                    f"{ht_block}"
                    f"{ft_block}"
                    f"{stats_block}\n\n"
                    f"🌟 STANDOUT PERFORMER: {motm}!\n\n"
                    f"A complete team performance from front to back. WE MARCH ON! UP THE {nick.upper()}! {emojis}"
                )
            elif drew:
                short = f"⏱️ FULL-TIME: {match_label}! Big point secured after a relentless battle! Proud of the boys! 💥"
                story = (
                    f"📊 POST-MATCH REVIEW!\n\n"
                    f"{match_label}\n\n"
                    f"A hard-fought point earned through relentless work rate across 90 minutes:"
                    f"{ht_block}"
                    f"{ft_block}"
                    f"{stats_block}\n\n"
                    f"Solid foundation to build upon. UP THE {nick.upper()}! {emojis}"
                )
            else:
                short = f"⏱️ FULL-TIME: {match_label}. A tough afternoon for the {nick}, but we stand together through thick and thin! {emojis}"
                story = (
                    f"📊 POST-MATCH REVIEW: {match_label}\n\n"
                    f"The boys fought until the final whistle, but it wasn't our day."
                    f"{ht_block}"
                    f"{ft_block}"
                    f"{stats_block}\n\n"
                    f"Thank you to the incredible travelling supporters! We stick together and bounce back. UP THE {nick.upper()}! {emojis}"
                )
            discussion = (
                f"📊 FULL MATCH RATINGS & REVIEW: {match_label}!\n"
                f"{ht_block}"
                f"{ft_block}"
                f"{stats_block}\n\n"
                f"Who was your Man of the Match across the entire 90 minutes? Drop your player ratings and reactions below! ⭐👇"
            )

    else:  # fixture / generic
        short = f"⚽ Matchday: {team} face {opponent}! Kickoff soon."
        story = f"⚽ MATCHDAY!\n\n{team} take on {opponent} in today's crucial fixture. Venue: {context_data.get('venue', 'Home')}.\n\nCome on boys, let's get the job done!"
        discussion = f"⚽ MATCHDAY: {team} vs {opponent}!\n\nDrop your exact score predictions below! Whoever gets it right gets a shoutout! 🔮👇"

    return {
        "short": f"{short}{tag_suffix}",
        "story": f"{story}{tag_suffix}",
        "discussion": f"{discussion}{tag_suffix}",
    }


async def generate_post_variations(
    context_type: str,
    context_data: dict[str, Any],
    tone: str = "hype",
    language: str = "english",
    default_hashtags: str | None = None,
    api_key: str | None = None,
) -> dict[str, str]:
    """Generate 3 social media post variations (short, story, discussion) using Gemini Flash in a single request.

    Falls back to deterministic templates if no API key is available or request fails.
    """
    active_key = api_key or settings.GEMINI_API_KEY
    if not active_key or not active_key.strip():
        logger.info("No Gemini API key provided. Using template fallback.")
        return _get_fallback_variations(context_type, context_data, tone, language, default_hashtags)

    # Tone instructions
    tone_guides = {
        "hype": "High-energy, passionate, enthusiastic, heavy on emojis, celebrating the club's pride.",
        "banter": "Cheeky, playful, sarcastic, witty, teasing rival fans, confident swagger.",
        "professional": "Official club PR style, factual, respectful, clean, objective journalism.",
    }
    tone_desc = tone_guides.get(tone.lower(), tone_guides["hype"])

    # Language instructions
    lang_guides = {
        "english": "Natural, engaging English.",
        "banglish": "Bengali words written phonetically in English alphabet (Bengali transliteration/Banglish), lively football fan group style.",
        "bengali": "Standard natural Bengali script (বাংলা), emotionally resonant for football supporters.",
    }
    lang_desc = lang_guides.get(language.lower(), lang_guides["english"])

    target_club = context_data.get("club") or context_data.get("team") or "Club"
    opponent_club = context_data.get("opponent") or "Opponent"
    venue_str = context_data.get("venue") or "Stadium"
    league_str = context_data.get("league") or "League"

    from app.services.team_intelligence import find_club_info
    c_info = find_club_info(target_club)
    c_name = (c_info.get("name") if c_info else None) or target_club
    c_nick = (c_info.get("short_name") if c_info else None) or target_club.replace(" FC", "").replace(" AFC", "").replace(" CF", "").strip()
    c_stadium = (c_info.get("stadium") if c_info else None) or venue_str

    system_instruction = (
        f"You are the expert social media manager for the official {c_name} ({c_nick}) page. "
        f"The club plays at {c_stadium} in the {league_str}. Harness the voice and pride of {c_nick}. "
        "Your task is to take the provided verified match or news facts and generate 3 distinct post variations. "
        "Strict rules:\n"
        "1. Do NOT invent unverified facts, injuries, or events.\n"
        "2. When Context Type is 'injury', treat this as an unexpected injury concern / forced change: express concern and well wishes for a speedy recovery to the injured player, rally the supporters, and introduce the incoming substitute (do NOT treat it as a routine tactical substitution).\n"
        "3. When Context Type is 'halftime':\n"
        "   - You MUST explicitly include and summarize ALL the verified first-half key moments provided in the facts (every goal, injury setback, substitution, card).\n"
        "   - 'short': A punchy 1-2 sentence recap naming the key goalscorer/turning point and the score at the interval.\n"
        "   - 'story': A detailed, structured narrative breakdown of the opening 45 minutes, summarizing the flow of the match and explicitly bulleting or narrating every first-half moment (goals, injuries, and substitutions) before rallying supporters for the 2nd half.\n"
        "   - 'discussion': An engaging fan-focused debate highlighting the first-half drama and asking supporters for their opinion on the key incidents.\n"
        "   - Do NOT mention, invent, or hint at any second-half events.\n"
        "4. When Context Type is 'fulltime':\n"
        "   - Celebrate the final whistle scoreline and highlight the decisive second-half key moments and drama that sealed the outcome.\n"
        "   - Explicitly weave in the goals and key incidents provided in the context.\n"
        "5. When Context Type is 'analysis':\n"
        "   - Synthesize the complete 90-minute encounter by connecting the First-Half Key Moments and the Second-Half Key Moments to tell the complete narrative of the match.\n"
        "   - STRICT ZERO-HALLUCINATION POLICY FOR STATS: Only mention match statistics if verified stats are explicitly provided in 'stats'. If NO verified stats are provided, do NOT invent, estimate, or hallucinate possession percentages, shot counts, xG, or pass accuracy numbers—base the tactical breakdown strictly on the verified scoreline, goals, cards, substitutions, and key moments provided.\n"
        "   - 'short': A punchy conclusion highlighting the scoreline, outcome, and primary difference-maker.\n"
        "   - 'story': A rich tactical narrative reviewing how the first half set up the second half, narrating the key moments from both halves, and celebrating the result.\n"
        "   - 'discussion': An engaging fan-debate prompt reviewing the tactical decisions and asking supporters for their player ratings and reactions.\n"
        "6. Do NOT output any hashtags (hashtags are appended automatically by the system).\n"
        f"7. Tone: {tone_desc}\n"
        f"8. Language: {lang_desc}\n"
        "9. Output must be strictly a JSON object with exactly three keys:\n"
        '   "short": A punchy reaction highlighting the score and primary key moments.\n'
        '   "story": A captivating, multi-paragraph narrative post with paragraphs and emojis detailing all key moments.\n'
        '   "discussion": An engaging post specifically designed to get comments on Facebook, highlighting key moments and ending with an intriguing debate question.'
    )


    prompt = f"Context Type: {context_type}\nEvent/Story Facts:\n{json.dumps(context_data, indent=2, default=str)}"

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": system_instruction},
                    {"text": prompt},
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.7,
            "maxOutputTokens": 2500,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = None
            last_err = ""
            for model_name in GEMINI_MODELS:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={active_key}"
                try:
                    r = await client.post(
                        url,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                    )
                    if r.status_code == 200:
                        resp = r
                        break
                    else:
                        last_err = f"Model {model_name} returned {r.status_code}: {r.text[:120]}"
                        logger.warning(last_err)
                except Exception as e:
                    last_err = f"Model {model_name} request failed: {e}"
                    logger.warning(last_err)

            if not resp or resp.status_code != 200:
                logger.warning(
                    "All Gemini candidate models failed (%s). Using fallback.",
                    last_err,
                )
                return _get_fallback_variations(context_type, context_data, tone, language, default_hashtags)

            data = resp.json()
            raw_text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )

            # Clean and parse JSON safely
            cleaned_text = raw_text.strip()
            if cleaned_text.startswith("```"):
                lines = cleaned_text.splitlines()
                if lines and lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned_text = "\n".join(lines).strip()

            try:
                parsed = json.loads(cleaned_text)
            except Exception:
                start = cleaned_text.find("{")
                end = cleaned_text.rfind("}")
                if start != -1 and end != -1 and end > start:
                    parsed = json.loads(cleaned_text[start:end + 1])
                else:
                    raise

            tag_suffix = _format_hashtags(default_hashtags)

            return {
                "short": f"{parsed.get('short', '').strip()}{tag_suffix}",
                "story": f"{parsed.get('story', '').strip()}{tag_suffix}",
                "discussion": f"{parsed.get('discussion', '').strip()}{tag_suffix}",
            }

    except Exception as exc:
        logger.error("Error communicating with Gemini API: %s. Using fallback.", exc)
        return _get_fallback_variations(context_type, context_data, tone, language, default_hashtags)

