import React, { useState } from "react";
import type { User, UserProfileUpdatePayload } from "../types/user";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  user: User | null;
  onUpdateProfile: (payload: UserProfileUpdatePayload) => Promise<any>;
}

export const AccountApiKeysModal: React.FC<Props> = ({
  isOpen,
  onClose,
  user,
  onUpdateProfile,
}) => {
  const [sportapiKey, setSportapiKey] = useState("");
  const [geminiKey, setGeminiKey] = useState("");
  const [footballDataKey, setFootballDataKey] = useState("");
  const [apiSportsKey, setApiSportsKey] = useState("");

  const [showSportapiKey, setShowSportapiKey] = useState(false);
  const [showGeminiKey, setShowGeminiKey] = useState(false);
  const [showFootballKey, setShowFootballKey] = useState(false);
  const [showApiSportsKey, setShowApiSportsKey] = useState(false);

  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);

    const payload: UserProfileUpdatePayload = {};
    if (sportapiKey.trim()) payload.sportapi_key = sportapiKey.trim();
    if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
    if (footballDataKey.trim()) payload.football_data_key = footballDataKey.trim();
    if (apiSportsKey.trim()) payload.api_sports_key = apiSportsKey.trim();

    try {
      await onUpdateProfile(payload);
      setMessage("Account API keys updated successfully! Active providers updated.");
      setSportapiKey("");
      setGeminiKey("");
      setFootballDataKey("");
      setApiSportsKey("");
      setTimeout(() => {
        setMessage(null);
        onClose();
      }, 1500);
    } catch (err: any) {
      setError(err.message || "Failed to update API keys");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-fade-in">
      <div className="bg-slate-900 border border-slate-800 w-full max-w-lg rounded-2xl p-6 shadow-2xl relative space-y-4 max-h-[90vh] overflow-y-auto">
        {/* Close Button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white transition p-1 text-lg"
          title="Close"
        >
          ✕
        </button>

        {/* Modal Header */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-xl">
            🔑
          </div>
          <div>
            <h2 className="text-lg font-bold text-white tracking-tight">Account API Keys & Data Providers</h2>
            <p className="text-xs text-slate-400">
              Keys apply across all your club workspaces ({user?.email})
            </p>
          </div>
        </div>

        {/* Status Pills */}
        <div className="grid grid-cols-2 gap-2.5 p-3 rounded-xl bg-slate-950/60 border border-slate-800 text-xs">
          <div>
            <span className="text-slate-400 block text-[11px] mb-1">SportAPI.ai:</span>
            {user?.has_sportapi_key ? (
              <span className="inline-flex items-center gap-1 font-semibold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-full text-[11px]">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                Active (2,000/day)
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 font-medium text-slate-400 bg-slate-800/60 border border-slate-700/50 px-2 py-0.5 rounded-full text-[11px]">
                Offline Simulator
              </span>
            )}
          </div>

          <div>
            <span className="text-slate-400 block text-[11px] mb-1">Google Gemini AI:</span>
            {user?.has_gemini_key ? (
              <span className="inline-flex items-center gap-1 font-semibold text-purple-400 bg-purple-500/10 border border-purple-500/20 px-2 py-0.5 rounded-full text-[11px]">
                <span className="w-1.5 h-1.5 rounded-full bg-purple-400" />
                Active (Gemini 2.5)
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 font-medium text-slate-400 bg-slate-800/60 border border-slate-700/50 px-2 py-0.5 rounded-full text-[11px]">
                Offline AI Fallback
              </span>
            )}
          </div>

          <div>
            <span className="text-slate-400 block text-[11px] mb-1">Football-Data.org:</span>
            {user?.has_football_data_key ? (
              <span className="inline-flex items-center gap-1 font-semibold text-sky-400 bg-sky-500/10 border border-sky-500/20 px-2 py-0.5 rounded-full text-[11px]">
                Active (v4 API)
              </span>
            ) : (
              <span className="text-slate-500 text-[11px]">Not configured</span>
            )}
          </div>

          <div>
            <span className="text-slate-400 block text-[11px] mb-1">API-Sports / Football:</span>
            {user?.has_api_sports_key ? (
              <span className="inline-flex items-center gap-1 font-semibold text-amber-400 bg-amber-500/10 border border-amber-500/20 px-2 py-0.5 rounded-full text-[11px]">
                Active (v3 API)
              </span>
            ) : (
              <span className="text-slate-500 text-[11px]">Not configured</span>
            )}
          </div>
        </div>

        {/* Alerts */}
        {message && (
          <div className="p-3 bg-emerald-950/60 border border-emerald-500/30 rounded-xl text-xs text-emerald-200">
            {message}
          </div>
        )}
        {error && (
          <div className="p-3 bg-red-950/60 border border-red-500/30 rounded-xl text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {/* 1. SportAPI.ai Key */}
          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <label className="font-semibold text-slate-200 flex items-center gap-1.5">
                <span>⚽ SportAPI.ai Key</span>
                <span className="text-[10px] text-slate-400 font-normal">(sk_live_...)</span>
              </label>
              <a
                href="https://sportapi.ai/profile?tab=keys"
                target="_blank"
                rel="noreferrer"
                className="text-indigo-400 hover:text-indigo-300 text-[11px] underline"
              >
                sportapi.ai/profile ↗
              </a>
            </div>
            <div className="relative">
              <input
                type={showSportapiKey ? "text" : "password"}
                placeholder={user?.has_sportapi_key ? "•••••••••••••••• (Leave blank to keep current)" : "sk_live_..."}
                value={sportapiKey}
                onChange={(e) => setSportapiKey(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
              />
              <button
                type="button"
                onClick={() => setShowSportapiKey(!showSportapiKey)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-200 text-xs"
              >
                {showSportapiKey ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          {/* 2. Google Gemini API Key */}
          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <label className="font-semibold text-slate-200 flex items-center gap-1.5">
                <span>✨ Google Gemini AI Key</span>
              </label>
              <a
                href="https://aistudio.google.com/app/apikey"
                target="_blank"
                rel="noreferrer"
                className="text-purple-400 hover:text-purple-300 text-[11px] underline"
              >
                aistudio.google.com ↗
              </a>
            </div>
            <div className="relative">
              <input
                type={showGeminiKey ? "text" : "password"}
                placeholder={user?.has_gemini_key ? "•••••••••••••••• (Leave blank to keep current)" : "AIzaSy..."}
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-purple-500"
              />
              <button
                type="button"
                onClick={() => setShowGeminiKey(!showGeminiKey)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-200 text-xs"
              >
                {showGeminiKey ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          {/* 3. Football-Data.org API Token */}
          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <label className="font-medium text-slate-300 flex items-center gap-1.5">
                <span>🌐 Football-Data.org Token</span>
              </label>
              <a
                href="https://www.football-data.org/client/home"
                target="_blank"
                rel="noreferrer"
                className="text-sky-400 hover:text-sky-300 text-[11px] underline"
              >
                football-data.org/client/home ↗
              </a>
            </div>
            <div className="relative">
              <input
                type={showFootballKey ? "text" : "password"}
                placeholder={user?.has_football_data_key ? "•••••••••••••••• (Leave blank to keep current)" : "Paste token..."}
                value={footballDataKey}
                onChange={(e) => setFootballDataKey(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-500"
              />
              <button
                type="button"
                onClick={() => setShowFootballKey(!showFootballKey)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-200 text-xs"
              >
                {showFootballKey ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          {/* 4. API-Football / API-Sports Key */}
          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <label className="font-medium text-slate-300 flex items-center gap-1.5">
                <span>⚡ API-Football / API-Sports Key</span>
              </label>
              <a
                href="https://dashboard.api-football.com/profile?access"
                target="_blank"
                rel="noreferrer"
                className="text-amber-400 hover:text-amber-300 text-[11px] underline"
              >
                api-football.com/profile ↗
              </a>
            </div>
            <div className="relative">
              <input
                type={showApiSportsKey ? "text" : "password"}
                placeholder={user?.has_api_sports_key ? "•••••••••••••••• (Leave blank to keep current)" : "Paste API-Sports key..."}
                value={apiSportsKey}
                onChange={(e) => setApiSportsKey(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-amber-500"
              />
              <button
                type="button"
                onClick={() => setShowApiSportsKey(!showApiSportsKey)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-200 text-xs"
              >
                {showApiSportsKey ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          {/* Actions */}
          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-semibold text-slate-400 hover:text-white transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2 text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl shadow transition disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save Account Keys"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
