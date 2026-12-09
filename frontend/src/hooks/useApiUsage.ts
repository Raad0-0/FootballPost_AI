import { useEffect, useState } from "react";
import { getApiUsage, resetApiUsage } from "../api/usage";
import type { ApiUsage } from "../types/usage";

export function useApiUsage() {
  const [usage, setUsage] = useState<ApiUsage | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchUsage = async () => {
    try {
      const data = await getApiUsage();
      setUsage(data);
    } catch {
      // Fallback silently if unauthenticated
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async () => {
    try {
      const data = await resetApiUsage();
      setUsage(data);
      return data;
    } catch {
      // Fallback silently
    }
  };

  useEffect(() => {
    fetchUsage();
    // Refresh quota every 20 seconds for responsive rate tracking
    const interval = setInterval(fetchUsage, 20000);
    return () => clearInterval(interval);
  }, []);

  return { usage, loading, refresh: fetchUsage, resetUsage: handleReset };
}


