import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  getLeagues,
  getLeagueTeams,
  getTrackedTeam,
  setTrackedTeam,
} from "../api/teams";
import type { League, TeamSearchResult, TrackedTeam } from "../types/team";

export const TeamSelectPage: React.FC = () => {
  const { workspaceId } = useParams<{ workspaceId: string }>();
  const [leagues, setLeagues] = useState<League[]>([]);
  const [selectedLeague, setSelectedLeague] = useState<League | null>(null);
  const [leagueTeamsCache, setLeagueTeamsCache] = useState<Record<string, TeamSearchResult[]>>({});
  const [loadingTeams, setLoadingTeams] = useState(false);

  const [currentTeam, setCurrentTeam] = useState<TrackedTeam | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  // Load current team and leagues
  useEffect(() => {
    if (!workspaceId) return;
    getTrackedTeam(workspaceId)
      .then((t) => setCurrentTeam(t))
      .catch(() => setCurrentTeam(null));

    getLeagues()
      .then((data) => {
        const available = data || [];
        setLeagues(available);
        if (available.length > 0) {
          const defaultLg = available[0];
          setSelectedLeague(defaultLg);
          loadTeamsForLeague(defaultLg.id);
        }
      })
      .catch(() => {});
  }, [workspaceId]);

  const loadTeamsForLeague = async (leagueId: string) => {
    if (leagueTeamsCache[leagueId]) {
      return leagueTeamsCache[leagueId];
    }
    setLoadingTeams(true);
    try {
      const teams = await getLeagueTeams(leagueId);
      setLeagueTeamsCache((prev) => ({ ...prev, [leagueId]: teams }));
      return teams;
    } catch (err) {
      console.warn(`Failed to fetch teams for league ${leagueId}:`, err);
      return [];
    } finally {
      setLoadingTeams(false);
    }
  };

  const handleSelectLeague = async (league: League) => {
    setSelectedLeague(league);
    await loadTeamsForLeague(league.id);
  };

  const handleSelectTeam = async (team: TeamSearchResult) => {
    if (!workspaceId) return;
    setSaving(true);
    setError(null);
    try {
      await setTrackedTeam(workspaceId, {
        provider_name: "auto",
        provider_team_id: team.id,
        fd_team_id: team.fd_team_id || team.id,
        sportapi_team_id: team.sportapi_team_id,
        team_name: team.name,
        league_id: team.league_id,
        country: team.country,
        is_primary_team: true,
      });
      navigate(`/workspace/${workspaceId}/dashboard`);
    } catch (err: any) {
      setError(err.message || "Failed to set tracked team");
      setSaving(false);
    }
  };

  const displayedTeams = selectedLeague ? leagueTeamsCache[selectedLeague.id] || [] : [];

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-3">
          <span>⚽</span>
          <span>Select Club to Track</span>
        </h1>
        <p className="text-gray-400 text-sm mt-1">
          Select a league below to explore official verified clubs. Zero typing, zero quota waste.
        </p>
      </div>

      {currentTeam && (
        <div className="bg-emerald-950/40 border border-emerald-500/30 rounded-xl p-4 flex items-center justify-between">
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-400">
              Currently Tracking
            </span>
            <div className="text-base font-bold text-gray-100">
              {currentTeam.team_name} ({currentTeam.country || "League"})
            </div>
          </div>
          <span className="text-xs bg-emerald-500/20 text-emerald-300 px-3 py-1 rounded-full font-medium">
            Active
          </span>
        </div>
      )}

      {/* STEP 1: League Selection Pills */}
      <div className="space-y-2">
        <label className="block text-xs font-semibold text-gray-300 flex items-center justify-between">
          <span className="flex items-center gap-1.5">
            <span>🏆</span>
            <span>Browse by League:</span>
          </span>
          <span className="text-[11px] text-gray-400 font-normal">
            12 Tier-One Free-Tier Guaranteed Competitions
          </span>
        </label>
        <div className="flex flex-wrap gap-2">
          {leagues.map((lg) => {
            const isActive = selectedLeague?.id === lg.id;
            const badgeText = lg.country_badge || lg.flag || lg.id;
            return (
              <button
                key={lg.id}
                type="button"
                onClick={() => handleSelectLeague(lg)}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                  isActive
                    ? "bg-indigo-600 text-white border-indigo-500 shadow-md scale-[1.02]"
                    : "bg-gray-800/80 border-gray-700 text-gray-300 hover:text-white hover:bg-gray-700"
                }`}
              >
                <span className="px-1.5 py-0.5 rounded bg-black/40 text-[10px] font-mono tracking-wider font-extrabold text-indigo-300 border border-indigo-400/20">
                  {badgeText}
                </span>
                <span>{lg.name}</span>
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-950/60 border border-red-500/40 rounded-xl text-red-300 text-xs">
          {error}
        </div>
      )}

      {/* Clubs Display Grid */}
      <div className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-gray-400">
          {selectedLeague?.name || "League"} Clubs ({displayedTeams.length})
        </h2>

        {loadingTeams ? (
          <div className="text-center py-12 text-gray-500 text-sm animate-pulse flex items-center justify-center gap-2">
            <svg className="animate-spin h-4 w-4 text-indigo-400" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
            </svg>
            <span>Loading clubs for {selectedLeague?.name}...</span>
          </div>
        ) : displayedTeams.length === 0 ? (
          <div className="text-center py-10 bg-gray-800/40 rounded-2xl border border-dashed border-gray-700 p-6 text-sm text-gray-400">
            No official clubs found for this competition. Please select another league above.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
            {displayedTeams.map((team) => {
              const isSelected = currentTeam?.provider_team_id === team.id;
              return (
                <div
                  key={team.id}
                  className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 transition ${
                    isSelected
                      ? "bg-emerald-950/40 border-emerald-500/50"
                      : "bg-gray-800/80 border-gray-700/80 hover:border-gray-600 hover:bg-gray-800"
                  }`}
                >
                  <div className="flex items-center gap-2.5 truncate">
                    {team.badge_url ? (
                      <img
                        src={team.badge_url}
                        alt=""
                        className="w-7 h-7 object-contain shrink-0"
                        onError={(e) => {
                          (e.target as HTMLElement).style.display = "none";
                        }}
                      />
                    ) : (
                      <span className="text-xl shrink-0">🛡️</span>
                    )}
                    <div className="truncate">
                      <h3 className="font-bold text-gray-100 text-sm truncate">
                        {team.name}
                      </h3>
                      <p className="text-[11px] text-gray-400 truncate">
                        {team.short_name || team.country}
                      </p>
                    </div>
                  </div>

                  <button
                    onClick={() => handleSelectTeam(team)}
                    disabled={saving || isSelected}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition shrink-0 ${
                      isSelected
                        ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 cursor-default"
                        : "bg-indigo-600 hover:bg-indigo-500 text-white"
                    }`}
                  >
                    {isSelected ? "Active ✓" : saving ? "Saving..." : "Select"}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
