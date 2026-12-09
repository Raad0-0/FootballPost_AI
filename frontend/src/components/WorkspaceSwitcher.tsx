import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import type { Workspace } from "../types/workspace";

interface Props {
  workspaces: Workspace[];
  activeWorkspaceId: number | string;
}

export const WorkspaceSwitcher: React.FC<Props> = ({
  workspaces,
  activeWorkspaceId,
}) => {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  const activeWs = workspaces.find((w) => String(w.id) === String(activeWorkspaceId));

  const handleSelect = (wsId: number) => {
    setOpen(false);
    navigate(`/workspace/${wsId}/dashboard`);
  };

  return (
    <div className="relative inline-block text-left">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 bg-gray-800/90 hover:bg-gray-700 text-white px-3 py-1.5 rounded-xl border border-gray-700 text-xs sm:text-sm font-semibold transition shadow-sm"
      >
        <span className="text-emerald-400">🛡️</span>
        <span className="max-w-[150px] sm:max-w-[180px] truncate">
          {activeWs?.workspace_name || "Select Club"}
        </span>
        <span className="text-[10px] bg-slate-900 px-1.5 py-0.5 rounded text-slate-400 border border-slate-700">
          {workspaces.length}/2
        </span>
        <span className="text-gray-400 text-xs">▼</span>
      </button>

      {open && (
        <>
          <div
            className="fixed inset-0 z-40"
            onClick={() => setOpen(false)}
          />
          <div className="absolute left-0 mt-2 w-72 rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl z-50 py-1.5 overflow-hidden animate-fade-in">
            <div className="px-3.5 py-2 flex items-center justify-between border-b border-slate-800 text-xs text-slate-400 font-semibold uppercase tracking-wider">
              <span>Tracked Clubs</span>
              <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${workspaces.length >= 2 ? "bg-amber-500/20 text-amber-300" : "bg-emerald-500/20 text-emerald-300"}`}>
                {workspaces.length}/2 Active
              </span>
            </div>

            <div className="py-1 max-h-60 overflow-y-auto">
              {workspaces.map((ws) => {
                const isSelected = String(ws.id) === String(activeWorkspaceId);
                return (
                  <button
                    key={ws.id}
                    onClick={() => handleSelect(ws.id)}
                    className={`w-full text-left px-3.5 py-2.5 text-xs sm:text-sm flex items-center justify-between transition ${
                      isSelected
                        ? "bg-emerald-950/60 text-emerald-300 font-semibold border-l-2 border-emerald-500"
                        : "text-slate-200 hover:bg-slate-800"
                    }`}
                  >
                    <span className="truncate flex-1 pr-2">{ws.workspace_name}</span>
                    {isSelected ? (
                      <span className="text-emerald-400 text-[10px] uppercase font-bold bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/30">
                        Current
                      </span>
                    ) : (
                      <span className="text-slate-500 text-xs group-hover:text-slate-300">
                        Switch →
                      </span>
                    )}
                  </button>
                );
              })}
            </div>

            <div className="border-t border-slate-800 p-2">
              {workspaces.length < 2 ? (
                <button
                  onClick={() => {
                    setOpen(false);
                    navigate("/workspaces");
                  }}
                  className="w-full text-center text-xs py-2 bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 font-medium rounded-xl transition border border-indigo-500/30"
                >
                  + Add Second Club ({workspaces.length}/2)
                </button>
              ) : (
                <button
                  onClick={() => {
                    setOpen(false);
                    navigate("/workspaces");
                  }}
                  className="w-full text-center text-xs py-1.5 text-slate-400 hover:text-slate-200 font-medium hover:bg-slate-800 rounded-lg transition"
                >
                  Manage Tracked Clubs (2/2 Max) →
                </button>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
