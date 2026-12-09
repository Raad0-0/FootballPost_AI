import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import type { RegisterPayload } from "../types/user";

interface Props {
  onRegister: (payload: RegisterPayload | any, pass?: string) => Promise<any>;
}

export const RegisterPage: React.FC<Props> = ({ onRegister }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  // Optional API Keys
  const [showApiKeys, setShowApiKeys] = useState(false);
  const [sportapiKey, setSportapiKey] = useState("");
  const [geminiKey, setGeminiKey] = useState("");
  const [footballDataKey, setFootballDataKey] = useState("");
  const [apiSportsKey, setApiSportsKey] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters");
      return;
    }

    setLoading(true);
    try {
      const payload: RegisterPayload = {
        email,
        password,
      };
      if (sportapiKey.trim()) payload.sportapi_key = sportapiKey.trim();
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (footballDataKey.trim()) payload.football_data_key = footballDataKey.trim();
      if (apiSportsKey.trim()) payload.api_sports_key = apiSportsKey.trim();

      await onRegister(payload);
      navigate("/workspaces");
    } catch (err: any) {
      setError(err.message || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gray-900">
      <div className="max-w-lg w-full bg-gray-800 border border-gray-700/80 rounded-2xl p-8 shadow-2xl">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 text-3xl mb-3">
            ⚽
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Create ClubPost Account</h1>
          <p className="text-sm text-gray-400 mt-1">
            Manage your football club social media pages in one place
          </p>
        </div>

        {error && (
          <div className="mb-4 p-3 bg-red-950/60 border border-red-500/40 rounded-xl text-red-300 text-sm">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-gray-300 mb-1">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="manager@clubpost.dev"
              className="w-full bg-gray-900 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500 transition"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-300 mb-1">
              Password (min. 6 characters)
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full bg-gray-900 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500 transition"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-300 mb-1">
              Confirm Password
            </label>
            <input
              type="password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full bg-gray-900 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500 transition"
            />
          </div>

          {/* Optional API Keys Section */}
          <div className="pt-2">
            <button
              type="button"
              onClick={() => setShowApiKeys(!showApiKeys)}
              className="w-full flex items-center justify-between text-xs font-medium text-slate-300 bg-slate-900/80 hover:bg-slate-900 border border-slate-700 px-4 py-2.5 rounded-xl transition"
            >
              <span className="flex items-center gap-1.5">
                <span>🔑</span>
                <span>Live Football & AI API Keys</span>
                <span className="text-[11px] text-slate-500 font-normal">(Optional)</span>
              </span>
              <span className="text-slate-400">{showApiKeys ? "▲" : "▼"}</span>
            </button>

            {showApiKeys && (
              <div className="mt-2.5 p-4 bg-slate-950/70 border border-slate-800 rounded-xl space-y-3.5 animate-fade-in text-xs">
                <div className="p-2.5 bg-indigo-950/40 border border-indigo-500/20 rounded-lg text-[11px] text-indigo-300 leading-relaxed">
                  💡 <strong>Optional:</strong> Leave these blank to use the offline match simulator with full fixture calendars and realistic match simulations. Keys can also be added or updated anytime later.
                </div>

                {/* SportAPI.ai */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <label className="font-semibold text-slate-200">
                      ⚽ SportAPI.ai Key <span className="font-normal text-slate-400">(sk_live_...)</span>
                    </label>
                    <a
                      href="https://sportapi.ai/dashboard"
                      target="_blank"
                      rel="noreferrer"
                      className="text-indigo-400 hover:text-indigo-300 text-[11px] underline"
                    >
                      Get Key (Free 2k/day) ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    value={sportapiKey}
                    onChange={(e) => setSportapiKey(e.target.value)}
                    placeholder="sk_live_..."
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                  />
                  <p className="text-[11px] text-slate-500">
                    Powers live match tracking, authentic fixtures, and official squad lineups.
                  </p>
                </div>

                {/* Gemini API Key */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <label className="font-semibold text-slate-200">
                      ✨ Google Gemini API Key
                    </label>
                    <a
                      href="https://aistudio.google.com/app/apikey"
                      target="_blank"
                      rel="noreferrer"
                      className="text-purple-400 hover:text-purple-300 text-[11px] underline"
                    >
                      Free AI Key ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    value={geminiKey}
                    onChange={(e) => setGeminiKey(e.target.value)}
                    placeholder="AIzaSy..."
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-purple-500"
                  />
                </div>

                {/* Football-Data.org Token */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <label className="font-medium text-slate-300">
                      🌐 Football-Data.org Token
                    </label>
                    <a
                      href="https://www.football-data.org/client/home"
                      target="_blank"
                      rel="noreferrer"
                      className="text-sky-400 hover:text-sky-300 text-[11px] underline"
                    >
                      football-data.org ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    value={footballDataKey}
                    onChange={(e) => setFootballDataKey(e.target.value)}
                    placeholder="Optional token..."
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-500"
                  />
                </div>

                {/* API-Football / API-Sports Key */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <label className="font-medium text-slate-300">
                      ⚡ API-Football / API-Sports Key
                    </label>
                    <a
                      href="https://dashboard.api-football.com/profile?access"
                      target="_blank"
                      rel="noreferrer"
                      className="text-amber-400 hover:text-amber-300 text-[11px] underline"
                    >
                      api-football.com ↗
                    </a>
                  </div>
                  <input
                    type="password"
                    value={apiSportsKey}
                    onChange={(e) => setApiSportsKey(e.target.value)}
                    placeholder="Optional API-Sports key..."
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-amber-500"
                  />
                </div>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full mt-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-2.5 px-4 rounded-xl transition shadow-lg shadow-emerald-950 disabled:opacity-50"
          >
            {loading ? "Creating Account..." : "Create Account & Start"}
          </button>
        </form>

        <p className="text-center text-xs text-gray-400 mt-6">
          Already have an account?{" "}
          <Link to="/login" className="text-emerald-400 hover:underline font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
};
