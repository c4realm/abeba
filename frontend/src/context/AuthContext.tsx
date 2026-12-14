import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { apiRequest, refreshAccessToken, setAccessToken } from "../lib/api";
import type { UserProfile } from "../types/api";
import { AuthContext } from "./useAuth";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const queryClient = useQueryClient();

  const refreshProfile = useCallback(async (): Promise<UserProfile | null> => {
    try {
      const profile = await apiRequest<UserProfile>("/api/v1/auth/me/");
      setUser(profile);
      return profile;
    } catch {
      setUser(null);
      return null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      const token = await refreshAccessToken();
      if (!active) return;
      if (token) {
        await refreshProfile();
      }
      if (active) setIsLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [refreshProfile]);

  const login = useCallback(
    async (phone: string, password: string): Promise<UserProfile> => {
      const data = await apiRequest<{ access: string }>("/api/v1/auth/login/", {
        method: "POST",
        body: { phone, password },
        skipAuthRefresh: true,
      });
      setAccessToken(data.access);
      const profile = await apiRequest<UserProfile>("/api/v1/auth/me/");
      setUser(profile);
      queryClient.clear();
      return profile;
    },
    [queryClient],
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest("/api/v1/auth/logout/", { method: "POST", skipAuthRefresh: true });
    } catch {
      // Clear local session regardless of server logout response.
    }
    setAccessToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  return (
    <AuthContext.Provider value={{ user, isLoading, login, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}
