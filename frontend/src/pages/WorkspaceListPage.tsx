import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import type { Workspace, WorkspaceCreatePayload } from "../types/workspace";
import type { League, TeamSearchResult } from "../types/team";
import { getLeagues, getLeagueTeams, setTrackedTeam } from "../api/teams";
import { deleteWorkspace } from "../api/workspaces";

interface Props {
  workspaces: Workspace[];
  loading: boolean;
  onAddWorkspace: (payload: WorkspaceCreatePayload | string) => Promise<Workspace>;
  onDeleteWorkspace?: (id: number) => Promise<void> | void;
}

interface ClubPreset {
  name: string;
  badge: string;
  leagueCode: string;
  defaultHashtags: string;
}

const PRESET_CLUBS: ClubPreset[] = [
  { name: "Arsenal", badge: "🔴", leagueCode: "PL", defaultHashtags: "#COYG #Arsenal #PremierLeague" },
  { name: "Manchester City", badge: "🩵", leagueCode: "PL", defaultHashtags: "#ManCity #MCFC #PremierLeague" },
  { name: "Liverpool", badge: "🔴", leagueCode: "PL", defaultHashtags: "#YNWA #LFC #Liverpool" },
  { name: "Chelsea", badge: "🔵", leagueCode: "PL", defaultHashtags: "#CFC #Chelsea #PremierLeague" },
  { name: "Manchester United", badge: "🔴👹", leagueCode: "PL", defaultHashtags: "#MUFC #ManUtd #PremierLeague" },
  { name: "Wolverhampton Wanderers", badge: "🐺", leagueCode: "PL", defaultHashtags: "#Wolves #WWFC #PremierLeague" },
  { name: "Barcelona", badge: "🔵🔴", leagueCode: "PD", defaultHashtags: "#ViscaBarca #FCBarcelona #LaLiga" },
  { name: "Real Madrid", badge: "⚪", leagueCode: "PD", defaultHashtags: "#HalaMadrid #RealMadrid #LaLiga" },
  { name: "Bayern Munich", badge: "🔴⚪", leagueCode: "BL1", defaultHashtags: "#MiaSanMia #FCBayern #Bundesliga" },
  { name: "Borussia Dortmund", badge: "🟡⚫", leagueCode: "BL1", defaultHashtags: "#BVB #Dortmund #Bundesliga" },
  { name: "Paris Saint-Germain", badge: "🔵🔴", leagueCode: "FL1", defaultHashtags: "#PSG #AllezParis #Ligue1" },
  { name: "Juventus", badge: "⚪⚫", leagueCode: "SA", defaultHashtags: "#FinoAllaFine #ForzaJuve #SerieA" },
];

function generateHashtags(team: TeamSearchResult): string {
  const cleanShort = (team.short_name || team.name).replace(/[^a-zA-Z0-9]/g, "");
  const cleanFull = team.name.replace(/[^a-zA-Z0-9]/g, "");
  const cleanLeague = (team.league_name || "Football").replace(/[^a-zA-Z0-9]/g, "");
  const tags = [`#${cleanFull}`];
  if (cleanShort && cleanShort !== cleanFull && cleanShort.length > 2) {
    tags.unshift(`#${cleanShort}`);
  }
  if (cleanLeague && !tags.includes(`#${cleanLeague}`)) {
    tags.push(`#${cleanLeague}`);
  }
  return tags.join(" ");
}

export const WorkspaceListPage: React.FC<Props> = ({
  workspaces,
  loading,
  onAddWorkspace,
  onDeleteWorkspace,
}) => {
  // Leagues state
  const [leagues, setLeagues] = useState<League[]>([]);
  const [selectedLeague, setSelectedLeague] = useState<League | null>(null);
  const [leagueTeamsCache, setLeagueTeamsCache] = useState<Record<string, TeamSearchResult[]>>({});
  const [loadingTeams, setLoadingTeams] = useState(false);

  // Selected Club & Workspace Form
  const [selectedClub, setSelectedClub] = useState<TeamSearchResult | null>(null);
  const [selectedPreset, setSelectedPreset] = useState<ClubPreset | null>(PRESET_CLUBS[0]);
  const [wsName, setWsName] = useState(PRESET_CLUBS[0].name + " Social Hub");
  const [hashtags, setHashtags] = useState(PRESET_CLUBS[0].defaultHashtags);

  const [creating, setCreating] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  // Load Tier-One leagues on mount
  useEffect(() => {
    let isMounted = true;
    getLeagues()
      .then((data) => {
        if (!isMounted) return;
        const available = data || [];
        setLeagues(available);
        if (available.length > 0) {
          const defaultLg = available[0];
          setSelectedLeague(defaultLg);
          loadTeamsForLeague(defaultLg.id);
        }
      })
      .catch((err) => {
        console.warn("Could not load leagues:", err);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const loadTeamsForLeague = async (leagueId: string) => {
    if (leagueTeamsCache[leagueId]) {
      return leagueTeamsCache[leagueId];
    }
    setLoadingTeams(true);
    try {
      const teams = await getLeagueTeams(leagueId);
      setLeagueTeamsCache((prev) => ({ ...prev, [leagueId]: teams }));
      if (!selectedClub && teams.length > 0) {
        handleSelectClub(teams[0]);
      }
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

  const handleSelectClub = (team: TeamSearchResult) => {
    setSelectedClub(team);
    setSelectedPreset(null);
    setWsName(`${team.name} Social Hub`);
    setHashtags(generateHashtags(team));
  };

  const handleSelectPreset = async (preset: ClubPreset) => {
    setSelectedPreset(preset);
    setWsName(`${preset.name} Social Hub`);
    setHashtags(preset.defaultHashtags);

    // Switch to corresponding league if found
    const targetLg = leagues.find(
      (l) => l.id === preset.leagueCode || l.slug === preset.leagueCode || l.fd_code === preset.leagueCode
    );
    if (targetLg) {
      setSelectedLeague(targetLg);
      const teams = await loadTeamsForLeague(targetLg.id);
      const matched = teams.find(
        (t) =>
          t.name.toLowerCase().includes(preset.name.toLowerCase()) ||
          (t.short_name && t.short_name.toLowerCase().includes(preset.name.toLowerCase()))
      );
      if (matched) {
        setSelectedClub(matched);
      }
    }
  };

  const handleDeleteClub = async (id: number, clubName: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const confirmed = window.confirm(
      `Are you sure you want to remove "${clubName}"?\n\nThis will remove the club workspace, freeing up 1 of your 2 tracked club slots.`
    );
    if (!confirmed) return;

    setDeletingId(id);
    setError(null);
    try {
      if (onDeleteWorkspace) {
        await onDeleteWorkspace(id);
      } else {
        await deleteWorkspace(id);
      }
    } catch (err: any) {
      setError(err.message || "Failed to remove club");
    } finally {
      setDeletingId(null);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wsName.trim()) return;
    if (workspaces.length >= 2) {
      setError("Account club limit reached. You can only keep up to 2 clubs per account. Please remove an existing club before adding a new one.");
      return;
    }
    setCreating(true);
    setError(null);

    try {
      // 1. Create workspace with hashtags and defaults
      const created = await onAddWorkspace({
        workspace_name: wsName.trim(),
        default_hashtags: hashtags.trim(),
        default_language: "english",
        default_tone: "hype",
      });

      // 2. Automatically bind tracked team with both Football-Data and SportAPI IDs
      if (selectedClub) {
        try {
          await setTrackedTeam(created.id, {
            provider_name: "auto",
            provider_team_id: selectedClub.id,
            fd_team_id: selectedClub.fd_team_id || selectedClub.id,
            sportapi_team_id: selectedClub.sportapi_team_id,
            team_name: selectedClub.name,
            league_id: selectedClub.league_id,
            country: selectedClub.country,
            is_primary_team: true,
          });
        } catch (teamErr) {
          console.warn("Could not auto-bind tracked team:", teamErr);
        }
      }

      // 3. Directly navigate to Dashboard
      navigate(`/workspace/${created.id}/dashboard`);
    } catch (err: any) {
      setError(err.message || "Failed to create workspace");
    } finally {
      setCreating(false);
    }
  };

  const displayedTeams = selectedLeague ? leagueTeamsCache[selectedLeague.id] || [] : [];

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      {/* Hero Welcome */}
      <div className="mb-8">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-3">
          <span>⚽</span>
          <span>ClubPost Studio</span>
        </h1>
        <p className="text-gray-400 text-sm mt-1">
          High-engagement football post generation powered by Gemini AI, live match tracking, and verified club news.
        </p>
      </div>

      {/* Upfront Club Selection & Workspace Creation Card */}
      <div className="bg-gray-800/90 border border-gray-700/80 rounded-2xl p-6 shadow-xl mb-8">
        <div className="flex items-center justify-between mb-2">
          <div>
            <h2 className="text-base font-bold text-gray-100 flex items-center gap-2">
              <span>🚀</span>
              <span>Quick Onboarding: Choose Your Club</span>
            </h2>
            <p className="text-xs text-gray-400 mt-0.5">
              Select a league below to explore official verified clubs. Zero typing, zero quota waste.
            </p>
          </div>
        </div>

        {/* Quick Popular Club Presets */}
        <div className="flex flex-wrap gap-2 my-3">
          {PRESET_CLUBS.map((preset) => (
            <button
              key={preset.name}
              type="button"
              onClick={() => handleSelectPreset(preset)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                selectedPreset?.name === preset.name
                  ? "bg-indigo-600/30 border-indigo-500 text-indigo-200 shadow-sm"
                  : "bg-gray-900/60 border-gray-700/60 text-gray-400 hover:text-gray-200 hover:bg-gray-900"
              }`}
            >
              <span>{preset.badge}</span>
              <span>{preset.name}</span>
            </button>
          ))}
        </div>

        {/* STEP 1: League-First Selection Bar with Text Badges */}
        <div className="mt-4 mb-4">
          <label className="block text-xs font-semibold text-gray-300 mb-2 flex items-center justify-between">
            <span className="flex items-center gap-1.5">
              <span>🏆</span>
              <span>Select League:</span>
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
                      : "bg-gray-900/80 border-gray-700/80 text-gray-300 hover:text-white hover:bg-gray-900"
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

        {/* STEP 2: Official Club Cards Grid */}
        <div className="space-y-3 mb-5">
          <label className="block text-xs font-semibold text-gray-300 flex items-center justify-between">
            <span>Choose Team from {selectedLeague?.name || "League"}:</span>
            <span className="text-[11px] text-gray-400 font-normal">
              {displayedTeams.length} Official Clubs
            </span>
          </label>

          {loadingTeams ? (
            <div className="py-8 text-center text-xs text-gray-400 animate-pulse flex items-center justify-center gap-2">
              <svg className="animate-spin h-4 w-4 text-indigo-400" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
              <span>Loading official clubs roster...</span>
            </div>
          ) : displayedTeams.length > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2.5 max-h-64 overflow-y-auto p-1.5 bg-gray-900/40 rounded-xl border border-gray-800/80">
              {displayedTeams.map((team) => {
                const isSelected = selectedClub?.id === team.id || selectedClub?.name === team.name;
                return (
                  <button
                    key={team.id}
                    type="button"
                    onClick={() => handleSelectClub(team)}
                    className={`flex items-center gap-2.5 p-2.5 rounded-xl text-left border transition group ${
                      isSelected
                        ? "bg-indigo-600/30 border-indigo-500 text-white shadow-sm ring-1 ring-indigo-500 scale-[1.01]"
                        : "bg-gray-900/70 border-gray-800 hover:border-gray-700 text-gray-300 hover:text-white hover:bg-gray-800/80"
                    }`}
                  >
                    {team.badge_url ? (
                      <img
                        src={team.badge_url}
                        alt={team.name}
                        className="w-7 h-7 object-contain shrink-0"
                        onError={(e) => {
                          (e.target as HTMLElement).style.display = "none";
                        }}
                      />
                    ) : (
                      <span className="text-lg shrink-0">🛡️</span>
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold truncate group-hover:text-indigo-300 transition">
                        {team.name}
                      </p>
                      <p className="text-[10px] text-gray-400 truncate">
                        {team.short_name || team.country}
                      </p>
                    </div>
                    {isSelected && (
                      <span className="text-xs text-indigo-400 font-bold shrink-0">✓</span>
                    )}
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="p-4 bg-gray-900/60 border border-gray-800 rounded-xl text-center text-xs text-gray-400">
              No official clubs found for this competition. Please select another league above.
            </div>
          )}
        </div>

        {/* Target Club Connected Confirmation Banner */}
        {selectedClub && (
          <div className="p-3.5 mb-4 bg-emerald-950/40 border border-emerald-500/40 rounded-xl flex items-center justify-between">
            <div className="flex items-center gap-3">
              {selectedClub.badge_url ? (
                <img
                  src={selectedClub.badge_url}
                  alt=""
                  className="w-8 h-8 object-contain"
                  onError={(e) => {
                    (e.target as HTMLElement).style.display = "none";
                  }}
                />
              ) : (
                <span className="text-2xl">⚽</span>
              )}
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-bold text-emerald-400 uppercase tracking-wider">
                    TARGET CLUB CONNECTED:
                  </span>
                  <span className="text-sm font-extrabold text-white">
                    {selectedClub.name}
                  </span>
                </div>
                <p className="text-[11px] text-emerald-300/80 mt-0.5">
                  {selectedClub.league_name || "League"} • {selectedClub.country || "International"} • Ready for Live Fixtures & Match Stats
                </p>
              </div>
            </div>
            <span className="text-[11px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2.5 py-1 rounded-full font-semibold shrink-0">
              ✓ Verified & Linked
            </span>
          </div>
        )}

        {error && (
          <div className="mb-4 p-3 bg-red-950/60 border border-red-500/40 rounded-xl text-red-300 text-xs">
            {error}
          </div>
        )}

        {workspaces.length >= 2 ? (
          <div className="bg-amber-950/40 border border-amber-500/40 rounded-2xl p-4 text-xs text-amber-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <p className="font-bold text-amber-300 flex items-center gap-1.5">
                <span>🛡️</span>
                <span>Account Club Limit Reached (2/2 Active Clubs)</span>
              </p>
              <p className="text-amber-400/80 mt-1">
                You can keep up to 2 clubs per account. Switch between your 2 clubs anytime from the top bar, or delete one below to track a new club.
              </p>
            </div>
            <span className="px-3 py-1 rounded-xl bg-amber-500/20 text-amber-300 font-bold border border-amber-500/30 text-center whitespace-nowrap">
              2/2 Max Active
            </span>
          </div>
        ) : (
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                  Workspace / Page Name
                </label>
                <input
                  type="text"
                  required
                  value={wsName}
                  onChange={(e) => setWsName(e.target.value)}
                  placeholder="e.g. Arsenal Social Hub"
                  className="w-full bg-gray-900 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-indigo-500 transition"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                  Default Hashtags (Appended to posts)
                </label>
                <input
                  type="text"
                  value={hashtags}
                  onChange={(e) => setHashtags(e.target.value)}
                  placeholder="#ClubTag #Matchday"
                  className="w-full bg-gray-900 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-indigo-500 transition"
                />
              </div>
            </div>

            <div className="flex justify-end pt-1">
              <button
                type="submit"
                disabled={creating || !wsName.trim() || !selectedClub}
                className="w-full sm:w-auto bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-600 hover:to-purple-700 text-white font-bold px-6 py-2.5 rounded-xl text-sm transition shadow-lg disabled:opacity-50 flex items-center justify-center gap-2"
              >
                {creating ? (
                  <>
                    <svg className="animate-spin h-4 w-4 text-white" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                    </svg>
                    <span>Setting up workspace...</span>
                  </>
                ) : (
                  <>
                    <span>✨</span>
                    <span>Create & Launch Dashboard ({workspaces.length + 1}/2)</span>
                  </>
                )}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Workspaces Grid */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-400">
          Your Existing Workspaces ({workspaces.length})
        </h2>

        {loading ? (
          <div className="text-center py-12 text-gray-500 text-sm animate-pulse">
            Loading workspaces...
          </div>
        ) : workspaces.length === 0 ? (
          <div className="text-center py-12 bg-gray-800/40 rounded-2xl border border-dashed border-gray-700 p-8">
            <span className="text-4xl">🏟️</span>
            <h3 className="text-base font-semibold text-gray-200 mt-2">No workspaces yet</h3>
            <p className="text-xs text-gray-400 mt-1">
              Select your club above to immediately launch your AI-assisted workspace!
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {workspaces.map((ws) => (
              <div
                key={ws.id}
                className="group bg-gray-800/90 hover:bg-gray-800 border border-gray-700 hover:border-slate-600 rounded-2xl p-5 transition shadow-sm hover:shadow-lg flex flex-col justify-between gap-4"
              >
                <div
                  onClick={() => navigate(`/workspace/${ws.id}/dashboard`)}
                  className="flex items-center gap-3.5 cursor-pointer"
                >
                  <div className="w-11 h-11 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-xl group-hover:scale-105 transition shrink-0">
                    🛡️
                  </div>
                  <div className="min-w-0 flex-1">
                    <h3 className="font-bold text-gray-100 group-hover:text-indigo-400 transition text-base truncate">
                      {ws.workspace_name}
                    </h3>
                    <div className="flex items-center gap-2 text-[11px] text-gray-400 mt-0.5">
                      <span>Created {new Date(ws.created_at).toLocaleDateString()}</span>
                      {ws.default_hashtags && (
                        <span className="text-indigo-400/80 truncate max-w-[150px]">
                          {ws.default_hashtags}
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-gray-700/60">
                  <button
                    type="button"
                    onClick={(e) => handleDeleteClub(ws.id, ws.workspace_name, e)}
                    disabled={deletingId === ws.id}
                    className="flex items-center gap-1.5 text-xs text-red-400 hover:text-red-300 hover:bg-red-500/10 px-2.5 py-1.5 rounded-lg border border-red-500/20 transition disabled:opacity-50"
                    title={`Delete ${ws.workspace_name} and free up a club slot`}
                  >
                    {deletingId === ws.id ? (
                      <span>Removing...</span>
                    ) : (
                      <>
                        <span>🗑️</span>
                        <span>Remove Club</span>
                      </>
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={() => navigate(`/workspace/${ws.id}/dashboard`)}
                    className="flex items-center gap-1.5 text-xs font-semibold text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10 px-3 py-1.5 rounded-lg border border-indigo-500/20 transition"
                  >
                    <span>Enter Studio</span>
                    <span>→</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
