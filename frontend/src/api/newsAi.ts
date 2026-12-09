import { apiRequest } from "./client";
import type {
  ClubNews,
  AIPostGenerateRequest,
  AIPostGenerateResponse,
  NewsSource,
  DeepScoutResult,
} from "../types/ai";

export async function getClubNews(
  workspaceId: number | string,
  forceRefresh: boolean = false
): Promise<ClubNews[]> {
  const query = forceRefresh ? "?force_refresh=true" : "";
  return apiRequest<ClubNews[]>(`/api/workspaces/${workspaceId}/news${query}`);
}

export async function refreshNewsNow(
  workspaceId: number | string
): Promise<ClubNews[]> {
  return apiRequest<ClubNews[]>(`/api/workspaces/${workspaceId}/news/fetch-now`, {
    method: "POST",
  });
}

export async function triggerDeepScout(
  workspaceId: number | string,
  force: boolean = false
): Promise<DeepScoutResult> {
  const query = force ? "?force=true" : "";
  return apiRequest<DeepScoutResult>(
    `/api/workspaces/${workspaceId}/news/deep-scout${query}`,
    { method: "POST" }
  );
}

export async function getNewsSources(
  workspaceId: number | string
): Promise<NewsSource[]> {
  return apiRequest<NewsSource[]>(`/api/workspaces/${workspaceId}/sources`);
}

export async function addNewsSource(
  workspaceId: number | string,
  data: { source_name: string; source_url: string; source_type?: string }
): Promise<NewsSource> {
  return apiRequest<NewsSource>(`/api/workspaces/${workspaceId}/sources`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function toggleNewsSource(
  workspaceId: number | string,
  sourceId: number
): Promise<NewsSource> {
  return apiRequest<NewsSource>(
    `/api/workspaces/${workspaceId}/sources/${sourceId}/toggle`,
    { method: "PATCH" }
  );
}

export async function deleteNewsSource(
  workspaceId: number | string,
  sourceId: number
): Promise<void> {
  return apiRequest<void>(
    `/api/workspaces/${workspaceId}/sources/${sourceId}`,
    { method: "DELETE" }
  );
}

export async function generateAIPost(
  workspaceId: number | string,
  payload: AIPostGenerateRequest
): Promise<AIPostGenerateResponse> {
  return apiRequest<AIPostGenerateResponse>(`/api/workspaces/${workspaceId}/ai/generate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}


