export interface Workspace {
  id: number;
  owner_user_id: number;
  workspace_name: string;
  default_hashtags?: string;
  default_language?: string;
  default_tone?: string;
  has_gemini_key?: boolean;
  has_football_key?: boolean;
  football_provider?: string;
  created_at: string;
}

export interface WorkspaceCreatePayload {
  workspace_name: string;
  default_hashtags?: string;
  default_language?: string;
  default_tone?: string;
  gemini_api_key?: string;
  football_api_key?: string;
  football_provider?: string;
}

export interface WorkspaceUpdatePayload {
  workspace_name?: string;
  default_hashtags?: string;
  default_language?: string;
  default_tone?: string;
  gemini_api_key?: string;
  football_api_key?: string;
  football_provider?: string;
}
