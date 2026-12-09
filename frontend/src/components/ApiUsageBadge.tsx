import React, { useState, useRef, useEffect } from "react";
import { useApiUsage } from "../hooks/useApiUsage";
import { getQuotaVisuals } from "../utils/quota";

export const ApiUsageBadge: React.FC = () => {
  const { usage, refresh, resetUsage } = useApiUsage();
  const [isOpen, setIsOpen] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [countdown, setCountdown] = useState<number>(60);
  const closeTimeoutRef = useRef<any>(null);

  // Football-data metrics
  const fdData = usage?.football_data;
  const fdPercentage = usage?.primary_percentage ?? fdData?.percentage ?? 0;
  const fdRemaining = usage?.primary_remaining ?? fdData?.remaining_minute ?? 10;
  const fdLimit = fdData?.minute_limit ?? 10;
  const fdUsed = fdData?.used_minute ?? (fdLimit - fdRemaining);
  const fdStatus = fdData?.status ?? (fdPercentage >= 100 ? "blocked" : fdPercentage >= 70 ? "warning" : "ok");

  // SportAPI metrics
  const sportData = usage?.sportapi;
  const sportRemaining = sportData?.remaining ?? (500 - (sportData?.used_today ?? 0));
  const sportLimit = sportData?.daily_limit ?? 500;
  const sportUsed = sportData?.used_today ?? 0;

  // Sync live countdown seconds
  useEffect(() => {
    if (fdData?.resets_in_seconds) {
      setCountdown(fdData.resets_in_seconds);
    }
  }, [fdData?.resets_in_seconds]);

  // Ticking countdown effect when popover is open
  useEffect(() => {
    if (!isOpen) return;
    const timer = setInterval(() => {
      setCountdown((prev) => (prev > 1 ? prev - 1 : 60));
    }, 1000);
    return () => clearInterval(timer);
  }, [isOpen]);

  if (!usage) return null;

  const visuals = getQuotaVisuals(fdStatus);

  const handleMouseEnter = () => {
    if (closeTimeoutRef.current) clearTimeout(closeTimeoutRef.current);
    setIsOpen(true);
  };

  const handleMouseLeave = () => {
    closeTimeoutRef.current = setTimeout(() => {
      setIsOpen(false);
    }, 250);
  };

  const handleResetClick = async () => {
    setResetting(true);
    await resetUsage();
    await refresh();
    setResetting(false);
  };

  return (
    <div
      className="relative inline-block text-left"
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
    >
      {/* Navbar Quota Button with percentage focus */}
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold border transition-all duration-200 cursor-pointer shadow-sm ${
          visuals.badgeBg
        } ${isOpen ? "ring-2 ring-indigo-500/40" : ""}`}
        aria-expanded={isOpen}
      >
        <span className="flex items-center gap-1">
          <span className="text-sm">⚡</span>
          <span className="font-mono">{fdPercentage}%</span>
          <span className="hidden md:inline text-gray-300 font-medium">Footballdata</span>
        </span>

        {/* Small badge showing remaining calls */}
        <span className="px-1.5 py-0.5 rounded-md text-[10px] font-bold bg-black/40 border border-white/10 text-white/90">
          {fdRemaining} left
        </span>

        {fdStatus !== "ok" && (
          <span className="uppercase text-[9px] tracking-wider font-extrabold ml-0.5 text-amber-300">
            {visuals.label}
          </span>
        )}
      </button>

      {/* Floating Detailed Hover Popover */}
      {isOpen && (
        <div
          className="absolute right-0 top-full mt-2 w-80 sm:w-96 bg-gray-900/95 border border-gray-700/80 rounded-2xl shadow-2xl p-4 space-y-4 backdrop-blur-xl z-50 text-left animate-in fade-in zoom-in-95 duration-150"
          onMouseEnter={handleMouseEnter}
          onMouseLeave={handleMouseLeave}
        >
          {/* Popover Header */}
          <div className="flex items-center justify-between pb-2 border-b border-gray-800">
            <div className="flex items-center gap-2">
              <span className="text-base">🛡️</span>
              <div>
                <h4 className="text-xs font-bold text-white tracking-wide">API Quota & Rate Limit Guardian</h4>
                <p className="text-[10px] text-gray-400">Real-time multi-provider health</p>
              </div>
            </div>
            <span
              className={`text-[10px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider ${
                fdStatus === "ok"
                  ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                  : fdStatus === "warning"
                  ? "bg-yellow-500/20 text-yellow-300 border border-yellow-500/30"
                  : "bg-red-500/20 text-red-300 border border-red-500/30 animate-pulse"
              }`}
            >
              {fdStatus === "ok" ? "All Safe" : fdStatus}
            </span>
          </div>

          {/* Primary Focus: Football-Data.org (Lowest Limit: 10/min) */}
          <div className="p-3 bg-gradient-to-br from-indigo-950/40 to-slate-900/60 border border-indigo-500/30 rounded-xl space-y-2.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 font-bold text-xs text-indigo-200">
                <span>⚽</span>
                <span>Football-Data.org</span>
              </div>
              <span className="text-[10px] px-2 py-0.5 rounded-md bg-indigo-500/20 text-indigo-300 font-semibold border border-indigo-500/30">
                10 calls/min limit
              </span>
            </div>

            {/* Percentage Bar */}
            <div className="space-y-1">
              <div className="flex justify-between text-[11px]">
                <span className="text-gray-400">Current Minute Usage:</span>
                <span className="font-mono font-bold text-white">
                  {fdUsed} / {fdLimit} calls ({fdPercentage}%)
                </span>
              </div>
              <div className="w-full bg-gray-800 rounded-full h-2 overflow-hidden border border-gray-700/50">
                <div
                  className={`h-full transition-all duration-300 rounded-full ${
                    fdPercentage >= 90
                      ? "bg-red-500"
                      : fdPercentage >= 70
                      ? "bg-yellow-400"
                      : "bg-emerald-500"
                  }`}
                  style={{ width: `${Math.min(100, Math.max(5, fdPercentage))}%` }}
                />
              </div>
            </div>

            {/* Metrics Grid */}
            <div className="grid grid-cols-2 gap-2 pt-1 text-[11px]">
              <div className="p-2 bg-black/40 rounded-lg border border-white/5">
                <span className="text-gray-400 block text-[10px]">Calls Remaining:</span>
                <span className="text-sm font-extrabold text-emerald-400 font-mono">
                  {fdRemaining} left
                </span>
              </div>
              <div className="p-2 bg-black/40 rounded-lg border border-white/5">
                <span className="text-gray-400 block text-[10px]">Window Resets In:</span>
                <span className="text-sm font-extrabold text-indigo-300 font-mono">
                  {countdown}s
                </span>
              </div>
            </div>

            <p className="text-[10px] text-gray-400 leading-tight">
              ⚡ Monitored on a rolling 60-second window to prevent 429 lockout bans on the free tier.
            </p>
          </div>

          {/* Secondary: SportAPI.ai (Live Match Center) */}
          <div className="p-3 bg-gray-800/60 border border-gray-700/60 rounded-xl space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold text-gray-200">
              <div className="flex items-center gap-1.5">
                <span>⚡</span>
                <span>SportAPI.ai</span>
              </div>
              <span className="text-[10px] text-gray-400 font-mono">
                Resets 00:00 UTC (6 AM local)
              </span>
            </div>

            <div className="flex items-center justify-between text-[11px] text-gray-300">
              <span>Daily Free Quota:</span>
              <span className="font-mono text-emerald-400 font-bold">
                {sportRemaining} / {sportLimit} calls left
              </span>
            </div>

            <div className="w-full bg-gray-700/50 rounded-full h-1.5 overflow-hidden">
              <div
                className="h-full bg-emerald-400 rounded-full transition-all"
                style={{ width: `${Math.min(100, Math.max(2, (sportUsed / sportLimit) * 100))}%` }}
              />
            </div>
          </div>

          {/* Tertiary: Google Gemini AI */}
          <div className="p-2.5 bg-gray-800/40 border border-gray-700/40 rounded-xl flex items-center justify-between text-[11px]">
            <div className="flex items-center gap-1.5 font-medium text-gray-300">
              <span>✨</span>
              <span>Google Gemini AI</span>
            </div>
            <span className="font-mono text-indigo-300 text-[10px] bg-indigo-950/60 px-2 py-0.5 rounded border border-indigo-500/20">
              1,500/day free • 15 RPM
            </span>
          </div>

          {/* Popover Actions */}
          <div className="flex items-center justify-between pt-2 border-t border-gray-800/80 text-[11px]">
            <button
              type="button"
              onClick={refresh}
              className="text-gray-400 hover:text-white flex items-center gap-1 text-[11px] transition"
            >
              <span>↻</span>
              <span>Refresh Quotas</span>
            </button>

            <button
              type="button"
              onClick={handleResetClick}
              disabled={resetting}
              className="text-indigo-400 hover:text-indigo-300 font-semibold flex items-center gap-1 text-[11px] transition disabled:opacity-50"
              title="Reset local usage logs immediately"
            >
              <span>{resetting ? "Resetting..." : "Reset Counter"}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
