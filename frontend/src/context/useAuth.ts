import { createContext, useContext } from "react";

import type { UserProfile } from "../types/api";

export interface AuthContextValue {
  user: UserProfile | null;
  isLoading: boolean;
  login: (phone: string, password: string) => Promise<UserProfile>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<UserProfile | null>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
