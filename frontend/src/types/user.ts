export interface User {
  id: number;
  email: string;
  has_sportapi_key?: boolean;
  has_football_data_key?: boolean;
  has_api_sports_key?: boolean;
  has_gemini_key?: boolean;
  created_at: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  sportapi_key?: string;
  football_data_key?: string;
  api_sports_key?: string;
  gemini_api_key?: string;
}

export interface UserProfileUpdatePayload {
  sportapi_key?: string;
  football_data_key?: string;
  api_sports_key?: string;
  gemini_api_key?: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}
