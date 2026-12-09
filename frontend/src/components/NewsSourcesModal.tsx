import React, { useEffect, useState } from "react";
import {
  getNewsSources,
  addNewsSource,
  toggleNewsSource,
  deleteNewsSource,
} from "../api/newsAi";
import type { NewsSource } from "../types/ai";

interface Props {
  workspaceId: number | string;
  isOpen: boolean;
  onClose: () => void;
  onSourcesChanged?: () => void;
}

export const NewsSourcesModal: React.FC<Props> = ({
  workspaceId,
  isOpen,
  onClose,
  onSourcesChanged,
}) => {
  const [sources, setSources] = useState<NewsSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [newName, setNewName] = useState("");
  const [newUrl, setNewUrl] = useState("");
  const [newType, setNewType] = useState("press");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSources = async () => {
    setLoading(true);
    try {
      const data = await getNewsSources(workspaceId);
      setSources(data);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to load sources");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadSources();
    }
  }, [isOpen, workspaceId]);

  const handleToggle = async (sourceId: number) => {
    try {
      const updated = await toggleNewsSource(workspaceId, sourceId);
      setSources((prev) =>
        prev.map((s) => (s.id === sourceId ? updated : s))
      );
      onSourcesChanged?.();
    } catch (err: any) {
      setError(err.message || "Failed to toggle source");
    }
  };

  const handleDelete = async (sourceId: number) => {
    try {
      await deleteNewsSource(workspaceId, sourceId);
      setSources((prev) => prev.filter((s) => s.id !== sourceId));
      onSourcesChanged?.();
    } catch (err: any) {
      setError(err.message || "Failed to delete source");
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newUrl.trim()) return;

    setAdding(true);
    try {
      const created = await addNewsSource(workspaceId, {
        source_name: newName.trim(),
        source_url: newUrl.trim(),
        source_type: newType,
      });
      setSources((prev) => [...prev, created]);
      setNewName("");
      setNewUrl("");
      setError(null);
      onSourcesChanged?.();
    } catch (err: any) {
      setError(err.message || "Failed to add source");
    } finally {
      setAdding(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
      <div className="bg-slate-900 border border-slate-700 rounded-3xl w-full max-w-2xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="p-5 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <span>📡</span>
              <span>Dedicated News & RSS Sources</span>
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Routine updates only scrape from these verified dedicated links. Zero fabricated stories.
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white text-xl p-1.5 transition"
          >
            ✕
          </button>
        </div>

        {/* Content Body */}
        <div className="p-5 overflow-y-auto space-y-6 flex-1">
          {error && (
            <div className="p-3 bg-red-950/60 border border-red-500/40 rounded-xl text-xs text-red-300">
              {error}
            </div>
          )}

          {/* Sources List */}
          <div>
            <h3 className="text-xs font-bold text-slate-300 uppercase tracking-wider mb-3">
              Active Dedicated Feeds ({sources.length})
            </h3>

            {loading ? (
              <p className="text-xs text-slate-500 py-6 text-center animate-pulse">
                Loading dedicated club sources...
              </p>
            ) : sources.length === 0 ? (
              <p className="text-xs text-slate-500 py-6 text-center">
                No sources registered. Add a custom feed below!
              </p>
            ) : (
              <div className="space-y-2.5">
                {sources.map((src) => (
                  <div
                    key={src.id}
                    className={`p-3.5 rounded-2xl border transition flex items-center justify-between gap-3 ${
                      src.is_active
                        ? "bg-slate-800/80 border-slate-700/80"
                        : "bg-slate-900/50 border-slate-800 opacity-60"
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-semibold text-white truncate">
                          {src.source_name}
                        </span>
                        <span
                          className={`text-[10px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wider ${
                            src.source_type === "official"
                              ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                              : src.source_type === "press"
                              ? "bg-blue-500/10 text-blue-400 border border-blue-500/20"
                              : "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                          }`}
                        >
                          {src.source_type}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-400 truncate font-mono">
                        {src.source_url}
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleToggle(src.id)}
                        className={`px-3 py-1 text-xs rounded-xl font-medium transition ${
                          src.is_active
                            ? "bg-emerald-600/20 text-emerald-300 hover:bg-emerald-600/30"
                            : "bg-slate-800 text-slate-400 hover:text-slate-200"
                        }`}
                      >
                        {src.is_active ? "Active" : "Paused"}
                      </button>
                      <button
                        onClick={() => handleDelete(src.id)}
                        className="text-slate-500 hover:text-red-400 p-1.5 transition text-xs"
                        title="Delete source"
                      >
                        🗑️
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Add Custom Source Form */}
          <div className="pt-4 border-t border-slate-800">
            <h3 className="text-xs font-bold text-slate-300 uppercase tracking-wider mb-3">
              + Add Dedicated Feed or Fan Blog
            </h3>
            <form onSubmit={handleAdd} className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Source Name</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Daily Echo or Fan Blog"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Source Category</label>
                  <select
                    value={newType}
                    onChange={(e) => setNewType(e.target.value)}
                    className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                  >
                    <option value="press">Verified Press</option>
                    <option value="official">Official Club Channel</option>
                    <option value="fan">Fan Coverage / Blog</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Feed RSS or Web URL</label>
                <input
                  type="url"
                  required
                  placeholder="https://example.com/rss"
                  value={newUrl}
                  onChange={(e) => setNewUrl(e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                />
              </div>
              <button
                type="submit"
                disabled={adding}
                className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-semibold transition disabled:opacity-50"
              >
                {adding ? "Adding Source..." : "+ Add to Dedicated Sources"}
              </button>
            </form>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-800 bg-slate-900/60 flex justify-end">
          <button
            onClick={onClose}
            className="px-5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-semibold transition"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
