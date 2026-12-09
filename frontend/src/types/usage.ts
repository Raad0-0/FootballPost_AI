export interface ProviderQuotaDetail {
  name: string;
  minute_limit?: number;
  used_minute?: number;
  remaining_minute?: number;
  percentage: number;
  resets_in_seconds?: number;
  used_today: number;
  daily_limit: number;
  remaining?: number;
  status: "ok" | "warning" | "critical" | "blocked";
  warning_message?: string | null;
  resets_at?: string;
  rpm_limit?: number;
  notes?: string;
}

export interface ApiUsage {
  daily_limit: number;
  used_today: number;
  remaining: number;
  percentage: number;
  status: "ok" | "warning" | "critical" | "blocked";
  warning_message?: string | null;

  primary_provider?: string;
  primary_percentage?: number;
  primary_remaining?: number;
  primary_limit?: number;
  primary_label?: string;

  football_data?: ProviderQuotaDetail;
  sportapi?: ProviderQuotaDetail;
  gemini?: ProviderQuotaDetail;
  last_updated?: string;
}


