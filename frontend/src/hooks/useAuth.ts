import { useEffect, useState } from "react";
import { getCurrentUser, loginUser, logoutUser, registerUser, updateUserProfile } from "../api/auth";
import type { RegisterPayload, User, UserProfileUpdatePayload } from "../types/user";

export function useAuth() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = localStorage.getItem("clubpost_token");
    if (!token) {
      setLoading(false);
      return;
    }

    getCurrentUser()
      .then((data) => {
        setUser(data);
      })
      .catch(() => {
        localStorage.removeItem("clubpost_token");
        setUser(null);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  const refreshUser = async () => {
    try {
      const me = await getCurrentUser();
      setUser(me);
      return me;
    } catch (err) {
      return null;
    }
  };

  const login = async (email: string, pass: string) => {
    setError(null);
    try {
      await loginUser(email, pass);
      const me = await getCurrentUser();
      setUser(me);
      return me;
    } catch (err: any) {
      setError(err.message || "Login failed");
      throw err;
    }
  };

  const register = async (
    payloadOrEmail: RegisterPayload | string,
    pass?: string
  ) => {
    setError(null);
    try {
      const payload: RegisterPayload =
        typeof payloadOrEmail === "string"
          ? { email: payloadOrEmail, password: pass || "" }
          : payloadOrEmail;

      await registerUser(payload);
      await login(payload.email, payload.password);
    } catch (err: any) {
      setError(err.message || "Registration failed");
      throw err;
    }
  };

  const updateProfile = async (payload: UserProfileUpdatePayload) => {
    setError(null);
    try {
      const updated = await updateUserProfile(payload);
      setUser(updated);
      return updated;
    } catch (err: any) {
      setError(err.message || "Failed to update profile");
      throw err;
    }
  };

  const logout = async () => {
    try {
      await logoutUser();
    } finally {
      setUser(null);
    }
  };

  return {
    user,
    loading,
    error,
    login,
    register,
    logout,
    refreshUser,
    updateProfile,
    isAuthenticated: !!user,
  };
}

