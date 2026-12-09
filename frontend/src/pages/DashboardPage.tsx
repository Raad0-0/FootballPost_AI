import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getDashboard } from "../api/teams";
import { getWorkspace } from "../api/workspaces";
import { getClubNews, refreshNewsNow, triggerDeepScout } from "../api/newsAi";
import { LiveMatchBanner } from "../components/LiveMatchBanner";
import { PostStudioModal, type PostStudioContext } from "../components/PostStudioModal";
import { NewsSourcesModal } from "../components/NewsSourcesModal";
import { useDrafts } from "../hooks/useDrafts";
import { useLiveMatch } from "../hooks/useLiveMatch";
import type { DashboardData } from "../types/team";
import type { Workspace } from "../types/workspace";
import type { ClubNews } from "../types/ai";

export const DashboardPage: React.FC = () => {
  const { workspaceId } = useParams<{ workspaceId: string }>();
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [newsList, setNewsList] = useState<ClubNews[]>([]);
  const [newsSearch, setNewsSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingNews, setLoadingNews] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Dedicated Sources & Deep Scout State
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [scouting, setScouting] = useState(false);
  const [scoutMessage, setScoutMessage] = useState<string | null>(null);
  const [scoutCooldown, setScoutCooldown] = useState<number>(0);

  // AI Content Studio Modal State
  const [studioOpen, setStudioOpen] = useState(false);
  const [studioContext, setStudioContext] = useState<PostStudioContext | null>(null);

  useEffect(() => {
    if (scoutCooldown <= 0) return;
    const timer = setInterval(() => {
      setScoutCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [scoutCooldown]);

  const {
    match: liveMatch,
    fetching,
    cooldownSeconds,
    message,
    error: liveError,
    triggerFetchNow,
  } = useLiveMatch(workspaceId || "", dashboard?.live_match as any);

  const { drafts, refresh: refreshDrafts, copyDraftToClipboard } = useDrafts(workspaceId || "");

  const loadData = async () => {
    if (!workspaceId) return;
    setLoading(true);
    try {
      const [dashData, wsData, newsData] = await Promise.all([
        getDashboard(workspaceId),
        getWorkspace(workspaceId),
        getClubNews(workspaceId).catch(() => []),
      ]);
      setDashboard(dashData);
      setWorkspace(wsData);
      setNewsList(newsData);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  };

  const handleRefreshNews = async () => {
    if (!workspaceId) return;
    setLoadingNews(true);
    try {
      const freshNews = await refreshNewsNow(workspaceId);
      setNewsList(freshNews);
    } catch (err: any) {
      console.error("Failed to refresh news:", err);
    } finally {
      setLoadingNews(false);
    }
  };

  const handleDeepScout = async () => {
    if (!workspaceId || scouting || scoutCooldown > 0) return;
    setScouting(true);
    setScoutMessage(null);
    try {
      const res = await triggerDeepScout(workspaceId);
      if (res.articles && res.articles.length > 0) {
        setNewsList(res.articles);
      }
      setScoutMessage(res.message);
      if (res.cooldown_seconds_remaining > 0) {
        setScoutCooldown(res.cooldown_seconds_remaining);
      }
    } catch (err: any) {
      setScoutMessage(err.message || "Failed to execute Deep Scout");
    } finally {
      setScouting(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [workspaceId]);

  const openStudio = (context: PostStudioContext) => {
    setStudioContext(context);
    setStudioOpen(true);
  };

  const filteredNews = newsList.filter((item) => {
    if (!newsSearch.trim()) return true;
    const q = newsSearch.toLowerCase();
    const title = (item.headline || "").toLowerCase();
    const summary = (item.summary || "").toLowerCase();
    const source = (item.source_name || "").toLowerCase();
    return title.includes(q) || summary.includes(q) || source.includes(q);
  });

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-20 text-center text-gray-500 animate-pulse text-sm">
        Loading ClubPost Dashboard & Live Feeds...
      </div>
    );
  }

  if (error || !dashboard) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-8">
        <div className="bg-red-950/60 border border-red-500/40 rounded-2xl p-6 text-center text-red-300">
          <p className="font-semibold">{error || "Could not load workspace."}</p>
          <Link
            to="/workspaces"
            className="inline-block mt-3 px-4 py-2 bg-gray-800 hover:bg-gray-700 text-xs rounded-xl text-gray-200"
          >
            ← Back to Workspaces
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Workspace Header & Action Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-gray-800">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
              {dashboard.workspace_name}
            </h1>
            {workspace?.has_gemini_key ? (
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-semibold flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                Gemini Active
              </span>
            ) : (
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 font-semibold">
                ✨ Free-Tier AI Fallback
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 mt-1.5 text-xs text-gray-400">
            <div className="flex items-center gap-1.5">
              <span>Tracked Club:</span>
              {dashboard.tracked_team ? (
                <span className="font-bold text-emerald-400 flex items-center gap-1">
                  <span>🛡️</span>
                  <span>{dashboard.tracked_team.team_name}</span>
                </span>
              ) : (
                <span className="text-amber-400 font-medium">None selected</span>
              )}
            </div>

            {workspace?.default_hashtags && (
              <div className="hidden sm:flex items-center gap-1 text-slate-500">
                <span>•</span>
                <span className="text-slate-400 font-mono text-[11px]">
                  {workspace.default_hashtags}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Quick Actions */}
        <div className="flex items-center gap-2.5">
          <Link
            to={`/workspace/${workspaceId}/settings`}
            className="inline-flex items-center gap-1.5 bg-gray-800/80 hover:bg-gray-700 text-gray-300 text-xs font-semibold px-3.5 py-2 rounded-xl border border-gray-700 transition"
          >
            <span>⚙️</span>
            <span>Settings</span>
          </Link>
          <Link
            to={`/workspace/${workspaceId}/drafts`}
            className="inline-flex items-center gap-1.5 bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 text-xs font-semibold px-3.5 py-2 rounded-xl border border-indigo-500/30 transition"
          >
            <span>📋</span>
            <span>Drafts Queue ({drafts.length})</span>
          </Link>
          {!dashboard.tracked_team && (
            <Link
              to={`/workspace/${workspaceId}/teams`}
              className="inline-flex items-center gap-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold px-4 py-2 rounded-xl transition shadow-md"
            >
              <span>🔍</span>
              <span>Pick Club</span>
            </Link>
          )}
        </div>
      </div>

      {/* Main Dual-Zone Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* =========================================
            ZONE 1: MATCH CENTER (7 COLUMNS)
        ========================================= */}
        <div className="lg:col-span-7 space-y-6">
          {/* Live Match Hero Banner or "No Live Match" Card */}
          {(liveMatch || dashboard.live_match) ? (
            <Link
              to={`/workspace/${workspaceId}/match/${(liveMatch || dashboard.live_match)?.id}`}
              className="block group"
            >
              <LiveMatchBanner
                match={(liveMatch || dashboard.live_match)!}
                fetching={fetching}
                cooldownSeconds={cooldownSeconds}
                message={message}
                error={liveError}
                onFetchNow={triggerFetchNow}
              />
            </Link>
          ) : (
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex items-center justify-between shadow-sm">
              <div className="flex items-center gap-3.5">
                <span className="text-3xl">⏱️</span>
                <div>
                  <h3 className="text-sm font-bold text-slate-200">No Live Match in Progress</h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {dashboard.next_fixture
                      ? `Next: ${dashboard.next_fixture.home_team} vs ${dashboard.next_fixture.away_team} • ${dashboard.next_fixture.kickoff_time ? new Date(dashboard.next_fixture.kickoff_time).toLocaleDateString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "Upcoming"}`
                      : "Live tracking automatically engages on matchday kickoff."}
                  </p>
                </div>
              </div>
              {dashboard.next_fixture && (
                <Link
                  to={`/workspace/${workspaceId}/match/${dashboard.next_fixture.id}`}
                  className="px-3 py-1.5 rounded-xl bg-indigo-600/20 hover:bg-indigo-600/40 text-indigo-300 border border-indigo-500/30 text-xs font-semibold transition"
                >
                  Preview Next →
                </Link>
              )}
            </div>
          )}

          {/* Upcoming Matches (Next 3 Matches) */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <span>📅</span>
                <span>Upcoming Matches (Next 3)</span>
              </h2>
              <span className="text-[11px] text-slate-400">Click any to enter match</span>
            </div>

            <div className="space-y-2.5">
              {(dashboard.upcoming_fixtures && dashboard.upcoming_fixtures.length > 0
                ? dashboard.upcoming_fixtures
                : dashboard.next_fixture
                ? [dashboard.next_fixture]
                : []
              ).map((f) => (
                <Link
                  key={f.id}
                  to={`/workspace/${workspaceId}/match/${f.id}`}
                  className="block bg-slate-900/90 hover:bg-slate-800/80 border border-slate-800 hover:border-indigo-500/50 rounded-2xl p-4 transition shadow-sm group cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 text-[10px] text-indigo-400 font-bold uppercase mb-1">
                        <span>{f.league_name || "Matchday"}</span>
                        <span>•</span>
                        <span className="text-slate-400 font-normal">
                          {f.kickoff_time ? new Date(f.kickoff_time).toLocaleDateString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "Scheduled"}
                        </span>
                        {f.venue && <span className="text-slate-500 hidden sm:inline">• 🏟️ {f.venue}</span>}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-extrabold text-sm text-slate-100 group-hover:text-indigo-300 transition truncate">
                          {f.home_team} vs {f.away_team}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <button
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          openStudio({
                            contextType: "fixture",
                            headline: `Match Preview: ${f.home_team} vs ${f.away_team}`,
                            matchId: Number(f.id),
                            contextData: {
                              match: `${f.home_team} vs ${f.away_team}`,
                              kickoff_time: f.kickoff_time,
                              venue: f.venue,
                              league: f.league_name,
                            },
                          });
                        }}
                        className="px-2.5 py-1.5 rounded-xl bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 text-xs font-semibold transition"
                      >
                        ✨ AI Post
                      </button>
                      <span className="text-slate-500 group-hover:text-indigo-400 group-hover:translate-x-0.5 transition font-bold text-sm">
                        →
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </div>

          {/* Recent Results (Last 3 Matches) */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <span>🏁</span>
                <span>Recent Results (Last 3)</span>
              </h2>
              <span className="text-[11px] text-slate-400">Click any to enter match</span>
            </div>

            <div className="space-y-2.5">
              {(dashboard.recent_results && dashboard.recent_results.length > 0
                ? dashboard.recent_results
                : dashboard.recent_result
                ? [dashboard.recent_result]
                : []
              ).map((r) => (
                <Link
                  key={r.id}
                  to={`/workspace/${workspaceId}/match/${r.id}`}
                  className="block bg-slate-900/90 hover:bg-slate-800/80 border border-slate-800 hover:border-emerald-500/50 rounded-2xl p-4 transition shadow-sm group cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 text-[10px] text-emerald-400 font-bold uppercase mb-1">
                        <span>{r.league_name || "Finished"}</span>
                        <span>•</span>
                        <span className="text-slate-400 font-normal">Full Time</span>
                        {r.venue && <span className="text-slate-500 hidden sm:inline">• 🏟️ {r.venue}</span>}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-extrabold text-sm text-slate-100 group-hover:text-emerald-300 transition truncate">
                          {r.home_team} {r.home_score} - {r.away_score} {r.away_team}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <button
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          openStudio({
                            contextType: "result",
                            headline: `Full-Time: ${r.home_team} ${r.home_score} - ${r.away_score} ${r.away_team}`,
                            matchId: Number(r.id),
                            contextData: {
                              match: `${r.home_team} vs ${r.away_team}`,
                              score: `${r.home_score} - ${r.away_score}`,
                              league: r.league_name,
                            },
                          });
                        }}
                        className="px-2.5 py-1.5 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 text-xs font-semibold transition"
                      >
                        ✨ AI Wrap
                      </button>
                      <span className="text-slate-500 group-hover:text-emerald-400 group-hover:translate-x-0.5 transition font-bold text-sm">
                        →
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </div>

          {/* Drafts Queue Quick Access */}
          <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-white flex items-center gap-1.5">
                  <span>📋</span>
                  <span>Ready Drafts Queue</span>
                </h3>
                <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 border border-slate-700">
                  {drafts.length} posts
                </span>
              </div>
              <Link
                to={`/workspace/${workspaceId}/drafts`}
                className="text-xs font-semibold text-indigo-400 hover:text-indigo-300"
              >
                Manage Queue →
              </Link>
            </div>

            {drafts.length === 0 ? (
              <p className="text-xs text-slate-500 py-3 text-center">
                Drafts queue is empty. Generate posts from matches or news to store them here!
              </p>
            ) : (
              <div className="space-y-2">
                {drafts.slice(0, 3).map((d) => (
                  <div
                    key={d.id}
                    className="p-3 bg-slate-800/60 border border-slate-700/60 rounded-xl flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 text-[10px] text-indigo-400 font-bold uppercase tracking-wider mb-0.5">
                        <span>{d.post_type}</span>
                        <span className="text-slate-500">•</span>
                        <span className="text-slate-500 font-normal">
                          {new Date(d.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                        </span>
                      </div>
                      <p className="text-xs text-slate-300 truncate">
                        {d.content}
                      </p>
                    </div>

                    <button
                      onClick={() => copyDraftToClipboard(d)}
                      className="px-2.5 py-1 text-xs bg-indigo-600/20 hover:bg-indigo-600/40 text-indigo-300 rounded-lg font-medium transition whitespace-nowrap"
                    >
                      📋 Copy
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* =========================================
            ZONE 2: NEWS & TRANSFER CENTER (5 COLUMNS)
        ========================================= */}
        <div className="lg:col-span-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-1">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <span>📰</span>
              <span>Club News & Media</span>
            </h2>
            <div className="flex items-center gap-2">

              <button
                onClick={() => setSourcesOpen(true)}
                className="text-xs bg-slate-800 hover:bg-slate-700 text-slate-300 px-2.5 py-1 rounded-xl transition flex items-center gap-1 font-medium border border-slate-700"
                title="Manage Dedicated News Sources"
              >
                <span>⚙️ Sources</span>
              </button>
              <button
                onClick={handleRefreshNews}
                disabled={loadingNews}
                className="text-xs bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 px-2.5 py-1 rounded-xl transition flex items-center gap-1 font-medium disabled:opacity-50 border border-indigo-500/20"
                title="Poll dedicated saved sources"
              >
                <span>{loadingNews ? "Polling..." : "🔄 Poll Feeds"}</span>
              </button>
              <button
                onClick={handleDeepScout}
                disabled={scouting || scoutCooldown > 0}
                className="text-xs bg-purple-600/20 hover:bg-purple-600/30 text-purple-300 px-2.5 py-1 rounded-xl transition flex items-center gap-1 font-medium disabled:opacity-50 border border-purple-500/20"
                title="Scan internet via Global AI Deep Scout"
              >
                <span>
                  {scouting
                    ? "Scouting..."
                    : scoutCooldown > 0
                    ? `⏳ Deep Scout (${Math.floor(scoutCooldown / 60)}:${(scoutCooldown % 60).toString().padStart(2, "0")})`
                    : "🔍 Deep Scout"}
                </span>
              </button>
            </div>
          </div>

          {scoutMessage && (
            <div className="p-3 bg-purple-950/50 border border-purple-500/30 rounded-xl text-xs text-purple-200 flex items-center justify-between gap-2 animate-fade-in">
              <p className="flex-1">{scoutMessage}</p>
              <button
                onClick={() => setScoutMessage(null)}
                className="text-purple-400 hover:text-purple-200 text-sm font-bold px-1"
              >
                ✕
              </button>
            </div>
          )}

          {/* Unified News Real-Time Search Bar */}
          <div className="space-y-2">
            <div className="relative">
              <span className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-500 text-sm">
                🔍
              </span>
              <input
                type="text"
                placeholder="Search news by word (e.g. transfer, injury, Larin, ticket, contract)..."
                value={newsSearch}
                onChange={(e) => setNewsSearch(e.target.value)}
                className="w-full bg-slate-900 border border-slate-800 rounded-xl pl-9 pr-8 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition shadow-inner"
              />
              {newsSearch && (
                <button
                  onClick={() => setNewsSearch("")}
                  className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-white text-xs font-bold"
                  title="Clear search"
                >
                  ✕
                </button>
              )}
            </div>

            {/* Quick Keyword Pills */}
            <div className="flex flex-wrap items-center justify-between gap-1.5 text-[11px] px-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-slate-500 font-medium">Filter:</span>
                {["injury", "signing", "official", "tickets", "lineup"].map((kw) => (
                  <button
                    key={kw}
                    onClick={() => setNewsSearch(newsSearch.toLowerCase() === kw ? "" : kw)}
                    className={`px-2 py-0.5 rounded-lg border transition ${
                      newsSearch.toLowerCase() === kw
                        ? "bg-indigo-600/30 border-indigo-500 text-indigo-300 font-semibold"
                        : "bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    #{kw}
                  </button>
                ))}
              </div>

              <span className="text-slate-500 text-[10px]">
                {filteredNews.length} of {newsList.length} articles
              </span>
            </div>
          </div>

          {/* News List */}
          <div className="space-y-3 max-h-[640px] overflow-y-auto pr-1">
            {filteredNews.length === 0 ? (
              <div className="text-center py-12 bg-slate-900/60 rounded-2xl border border-dashed border-slate-800 p-6 text-xs text-slate-500">
                No articles found for this filter. Hit refresh to check live RSS feeds!
              </div>
            ) : (
              filteredNews.map((article) => {
                const isTier1 = article.credibility_tier === "tier1";
                const cleanSummary = (article.summary || "")
                  .replace(/<[^>]+>/g, " ")
                  .replace(/&(?:amp|quot|#39|lt|gt|nbsp);/g, " ")
                  .replace(/\s+/g, " ")
                  .trim();
                const displaySummary =
                  cleanSummary.startsWith("http://") ||
                  cleanSummary.startsWith("https://") ||
                  cleanSummary.startsWith("<") ||
                  cleanSummary.toLowerCase().includes("<a") ||
                  cleanSummary.toLowerCase().includes("href=") ||
                  cleanSummary.includes("View Full Coverage")
                    ? ""
                    : cleanSummary;

                return (
                  <div
                    key={article.id}
                    className="bg-slate-900/90 border border-slate-800 hover:border-slate-700/80 rounded-2xl p-4 space-y-3 transition shadow-sm group"
                  >
                    {/* Tags row */}
                    <div className="flex items-center justify-between text-[11px]">
                      <div className="flex items-center gap-2">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                            isTier1
                              ? "text-emerald-400 bg-emerald-500/10 border border-emerald-500/20"
                              : "text-slate-300 bg-slate-800/80 border border-slate-700/60"
                          }`}
                        >
                          {isTier1 ? "Tier 1 Verified" : "Trusted Report"}
                        </span>
                        {article.published_at && (
                          <span className="text-slate-500 text-[10px]">
                            {new Date(article.published_at).toLocaleDateString(undefined, {
                              month: "short",
                              day: "numeric",
                            })}
                          </span>
                        )}
                      </div>

                      <span className="text-slate-400 font-medium text-[11px] truncate max-w-[180px]">
                        {article.source_name}
                      </span>
                    </div>

                    {/* Headline */}
                    <h3 className="text-sm font-semibold text-slate-100 group-hover:text-indigo-300 transition leading-snug">
                      {article.headline}
                    </h3>

                    {/* Clean Summary snippet */}
                    {displaySummary && (
                      <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed">
                        {displaySummary}
                      </p>
                    )}


                    {/* Actions: Source Link & AI Post Button */}
                    <div className="flex items-center justify-between pt-2 border-t border-slate-800/80">
                      <a
                        href={article.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-indigo-400 font-medium transition"
                      >
                        <span>Source Link</span>
                        <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                        </svg>
                      </a>

                      <button
                        onClick={() =>
                          openStudio({
                            contextType: article.category,
                            headline: article.headline,
                            sourceUrl: article.source_url,
                            sourceName: article.source_name,
                            contextData: {
                              headline: article.headline,
                              summary: article.summary,
                              source: article.source_name,
                              category: article.category,
                            },
                          })
                        }
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-600 hover:to-purple-700 text-white text-xs font-bold transition shadow-sm"
                      >
                        <span>✨</span>
                        <span>AI Post</span>
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* AI Post Studio Modal */}
      <PostStudioModal
        isOpen={studioOpen}
        onClose={() => setStudioOpen(false)}
        workspaceId={workspaceId || ""}
        initialContext={studioContext}
        defaultTone={workspace?.default_tone}
        defaultLanguage={workspace?.default_language}
        defaultHashtags={workspace?.default_hashtags}
        onDraftSaved={refreshDrafts}
      />

      {/* Dedicated News Sources Management Modal */}
      <NewsSourcesModal
        isOpen={sourcesOpen}
        onClose={() => setSourcesOpen(false)}
        workspaceId={workspaceId || ""}
        onSourcesChanged={handleRefreshNews}
      />
    </div>
  );
};
