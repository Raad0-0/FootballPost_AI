import { apiRequest } from "./client";
import type {
  ClubJourneyData,
  DashboardData,
  League,
  TeamSearchResult,
  TrackedTeam,
  TrackedTeamCreatePayload,
} from "../types/team";

export async function getLeagues(): Promise<League[]> {
  return apiRequest<League[]>("/api/leagues");
}

export async function getLeagueTeams(leagueId: string): Promise<TeamSearchResult[]> {
  return apiRequest<TeamSearchResult[]>(`/api/leagues/${encodeURIComponent(leagueId)}/teams`);
}

export async function getWorkspaceLeagues(workspaceId: number | string): Promise<League[]> {
  return apiRequest<League[]>(`/api/workspaces/${workspaceId}/leagues`);
}

export async function getWorkspaceLeagueTeams(
  workspaceId: number | string,
  leagueId: string
): Promise<TeamSearchResult[]> {
  return apiRequest<TeamSearchResult[]>(`/api/workspaces/${workspaceId}/leagues/${encodeURIComponent(leagueId)}/teams`);
}

export async function searchTeams(
  workspaceId: number | string,
  query: string = ""
): Promise<TeamSearchResult[]> {
  const q = encodeURIComponent(query);
  return apiRequest<TeamSearchResult[]>(`/api/workspaces/${workspaceId}/teams/search?q=${q}`);
}

export async function searchGlobalTeams(query: string = ""): Promise<TeamSearchResult[]> {
  const q = encodeURIComponent(query);
  return apiRequest<TeamSearchResult[]>(`/api/teams/search?q=${q}`);
}


export async function getTrackedTeam(workspaceId: number | string): Promise<TrackedTeam> {
  return apiRequest<TrackedTeam>(`/api/workspaces/${workspaceId}/tracked-team`);
}

export async function setTrackedTeam(
  workspaceId: number | string,
  payload: TrackedTeamCreatePayload
): Promise<TrackedTeam> {
  return apiRequest<TrackedTeam>(`/api/workspaces/${workspaceId}/tracked-team`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getDashboard(workspaceId: number | string): Promise<DashboardData> {
  return apiRequest<DashboardData>(`/api/workspaces/${workspaceId}/dashboard`);
}

export async function getClubJourney(workspaceId: number | string): Promise<ClubJourneyData> {
  return apiRequest<ClubJourneyData>(`/api/workspaces/${workspaceId}/club-journey`);
}


