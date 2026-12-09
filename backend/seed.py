"""Database seeding script for ClubPost MVP.

Creates a ready-to-test user account, two distinct club workspaces,
tracked teams, matches, events, and sample post drafts.

Usage:
    cd backend
    python seed.py
"""

from datetime import datetime, timedelta, timezone

from app.core.security import hash_password
from app.db.database import Base, SessionLocal, engine, init_db
from app.db.models import (
    ApiQuotaSetting,
    ClubNews,
    ClubWorkspace,
    Match,
    MatchEvent,
    MatchSnapshot,
    PostDraft,
    TrackedTeam,
    User,
    WorkspaceNewsSource,
)


def seed_database() -> None:
    """Populate database with initial test data."""
    print("Initializing database tables...")
    init_db()

    db = SessionLocal()
    try:
        # 1. Clear existing seed data or create fresh
        user_email = "admin@clubpost.dev"
        user_pass = "password123"

        existing_user = db.query(User).filter(User.email == user_email).first()
        if existing_user:
            print(f"User '{user_email}' already exists. Removing old data for clean seed...")
            # Clean up user's workspaces
            workspaces = db.query(ClubWorkspace).filter(ClubWorkspace.owner_user_id == existing_user.id).all()
            for ws in workspaces:
                db.query(ClubNews).filter(ClubNews.workspace_id == ws.id).delete()
                db.query(WorkspaceNewsSource).filter(WorkspaceNewsSource.workspace_id == ws.id).delete()
                db.delete(ws)
            db.delete(existing_user)
            db.commit()

        # 2. Create Primary Admin User
        user = User(
            email=user_email,
            hashed_password=hash_password(user_pass),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f"[OK] Created user: {user.email} (Password: {user_pass})")

        # 3. Create Provider Quota Setting
        quota = db.query(ApiQuotaSetting).filter(ApiQuotaSetting.provider_name == "mock").first()
        if not quota:
            quota = ApiQuotaSetting(provider_name="mock", daily_limit=100)
            db.add(quota)
            db.commit()
            print("[OK] Configured mock provider daily quota limit: 100 calls/day")

        now = datetime.now(timezone.utc)

        # 4. Workspace 1: Southampton FC Page (Phase 1 Reference Club)
        from app.club_profiles import get_active_profile
        profile = get_active_profile("southampton")

        ws_saints = ClubWorkspace(
            owner_user_id=user.id,
            workspace_name=profile.workspace_name,
            default_hashtags=" ".join(profile.hashtags),
            default_language="english",
            default_tone="hype",
        )
        db.add(ws_saints)
        db.commit()
        db.refresh(ws_saints)

        # Tracked Team 1: Southampton FC
        team_saints = TrackedTeam(
            workspace_id=ws_saints.id,
            provider_name="mock",
            provider_team_id="mock-southampton",
            team_name=profile.club_name,
            league_id="Championship",
            country="England",
            is_primary_team=True,
        )
        db.add(team_saints)

        # Match 1: Upcoming Fixture (West Brom vs Southampton)
        match_fix_saints = Match(
            workspace_id=ws_saints.id,
            provider_match_id="mock-match-fix-saints-1",
            home_team="West Bromwich Albion",
            away_team="Southampton FC",
            kickoff_time=now + timedelta(days=2, hours=5),
            status="scheduled",
            league_name="Championship",
            venue="The Hawthorns",
        )
        db.add(match_fix_saints)

        # Match 2: Recent Finished Result (Southampton 2 - 1 Leeds United)
        match_res_saints = Match(
            workspace_id=ws_saints.id,
            provider_match_id="mock-match-res-saints-1",
            home_team="Southampton FC",
            away_team="Leeds United",
            kickoff_time=now - timedelta(days=4),
            status="finished",
            home_score=2,
            away_score=1,
            league_name="Championship",
            venue="St Mary's Stadium",
        )
        db.add(match_res_saints)
        db.commit()
        db.refresh(match_res_saints)

        # Events for Finished Match
        evt_res_1 = MatchEvent(
            match_id=match_res_saints.id,
            event_type="goal",
            minute=18,
            player_name="Adam Armstrong",
            team_name="Southampton FC",
            event_detail="Clinical bottom-corner strike from inside the box.",
        )
        evt_res_2 = MatchEvent(
            match_id=match_res_saints.id,
            event_type="goal",
            minute=52,
            player_name="Joël Piroe",
            team_name="Leeds United",
            event_detail="Header from a corner kick.",
        )
        evt_res_3 = MatchEvent(
            match_id=match_res_saints.id,
            event_type="substitution",
            minute=67,
            player_name="Ryan Fraser (IN) - Tyler Dibling (OUT)",
            team_name="Southampton FC",
            event_detail="Tactical attacking substitution.",
        )
        evt_res_4 = MatchEvent(
            match_id=match_res_saints.id,
            event_type="goal",
            minute=78,
            player_name="Will Smallbone",
            team_name="Southampton FC",
            event_detail="Trademark strike from the edge of the area.",
        )
        db.add_all([evt_res_1, evt_res_2, evt_res_3, evt_res_4])

        # Match 3: Active Live Match (Southampton FC vs West Bromwich Albion @ 38', 1-0)
        match_live_saints = Match(
            workspace_id=ws_saints.id,
            provider_match_id="mock-match-live-saints",
            home_team="Southampton FC",
            away_team="West Bromwich Albion",
            kickoff_time=now - timedelta(minutes=38),
            status="live",
            home_score=1,
            away_score=0,
            minute=38,
            league_name="Championship",
            venue="St Mary's Stadium",
        )
        db.add(match_live_saints)
        db.commit()
        db.refresh(match_live_saints)

        # Live Events for Southampton Match
        evt_live_1 = MatchEvent(
            match_id=match_live_saints.id,
            event_type="goal",
            minute=34,
            player_name="Adam Armstrong",
            team_name="Southampton FC",
            event_detail="Puts Southampton ahead with a sharp right-footed finish.",
        )
        evt_live_2 = MatchEvent(
            match_id=match_live_saints.id,
            event_type="yellow_card",
            minute=31,
            player_name="Flynn Downes",
            team_name="Southampton FC",
            event_detail="Tactical foul breaking up counter-attack.",
        )
        evt_live_3 = MatchEvent(
            match_id=match_live_saints.id,
            event_type="substitution",
            minute=36,
            player_name="Cameron Archer (IN) - Joe Aribo (OUT)",
            team_name="Southampton FC",
            event_detail="Tactical substitution on the wing.",
        )
        db.add_all([evt_live_1, evt_live_2, evt_live_3])

        # Sample Drafts for Southampton
        draft_goal = PostDraft(
            workspace_id=ws_saints.id,
            match_id=match_live_saints.id,
            post_type="goal",
            content="⚽ GOAL, SAINTS!\n\nAdam Armstrong puts Southampton ahead in the 34th minute.\n\nWest Brom 0-1 Southampton.\n\n#SaintsFC #SouthamptonFC #Championship",
            status="new",
        )
        draft_fixture = PostDraft(
            workspace_id=ws_saints.id,
            match_id=match_fix_saints.id,
            post_type="fixture",
            content="⚽ Matchday, Saints!\n\nSouthampton travel to face West Bromwich Albion in the Championship.\n\nKickoff: 8:00 PM GMT.\n\nLet’s get behind the boys. 🔴⚪\n\n#SaintsFC #SouthamptonFC #Championship",
            status="edited",
        )
        draft_rumour = PostDraft(
            workspace_id=ws_saints.id,
            match_id=match_res_saints.id,
            post_type="transfer",
            content="📢 TRANSFER RUMOUR\n\nAccording to Daily Echo, a new midfielder has been linked with Southampton.\n\nThis is not an official club announcement.\n\nWould you like to see this move happen, Saints fans?\n\n#SaintsFC #SouthamptonFC #Championship",
            status="new",
        )
        db.add_all([draft_goal, draft_fixture, draft_rumour])
        db.commit()

        from app.services.news_service import discover_and_save_club_sources
        discover_and_save_club_sources(db, ws_saints)
        print(f"[OK] Created Workspace 1: '{ws_saints.workspace_name}' tracking Southampton FC (with 3 matches, 3 drafts & dedicated news sources)")

        # 5. Workspace 2: FC Barcelona Hub (Secondary multi-workspace test)
        ws_barca = ClubWorkspace(
            owner_user_id=user.id,
            workspace_name="FC Barcelona Hub",
            default_hashtags="#ViscaBarca #FCBarcelona #LaLiga",
            default_language="english",
            default_tone="hype",
        )
        db.add(ws_barca)
        db.commit()
        db.refresh(ws_barca)


        # Tracked Team 2
        team_barca = TrackedTeam(
            workspace_id=ws_barca.id,
            provider_name="mock",
            provider_team_id="mock-barcelona",
            team_name="FC Barcelona",
            league_id="PD",
            country="Spain",
            is_primary_team=True,
        )
        db.add(team_barca)

        # Match: Recent Result
        match_res_barca = Match(
            workspace_id=ws_barca.id,
            provider_match_id="mock-match-res-2",
            home_team="FC Barcelona",
            away_team="Bayern Munich",
            kickoff_time=now - timedelta(days=4),
            status="finished",
            home_score=4,
            away_score=1,
            league_name="Champions League",
            venue="Montjuïc Stadium",
        )
        db.add(match_res_barca)
        db.commit()
        db.refresh(match_res_barca)

        # Sample Draft for Barcelona
        draft_barca_res = PostDraft(
            workspace_id=ws_barca.id,
            match_id=match_res_barca.id,
            post_type="fulltime",
            content="Full-Time: FC Barcelona 4-1 Bayern Munich\n\nFC Barcelona take all three points after a dominant performance!\n\nGoals:\n- Raphinha 1'\n- Robert Lewandowski 36'\n- Raphinha 45'\n- Raphinha 56'",
            status="copied",
        )
        db.add(draft_barca_res)
        db.commit()
        print(f"[OK] Created Workspace 2: '{ws_barca.workspace_name}' tracking FC Barcelona (with 1 match & 1 draft)")

        print("\n" + "=" * 60)
        print("SEEDING COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print(f"Login Email:    {user_email}")
        print(f"Login Password: {user_pass}")
        print(f"Workspace 1:    ID {ws_saints.id} -> {ws_saints.workspace_name}")
        print(f"Workspace 2:    ID {ws_barca.id} -> FC Barcelona Hub")
        print("\nStart the web application:")
        print("  Backend:  cd backend; python -m uvicorn app.main:app --reload")
        print("  Frontend: cd frontend; npm run dev")
        print("=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
