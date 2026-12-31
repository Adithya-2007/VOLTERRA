import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  apiFetch,
  clearAuthSession,
  getAccessToken,
  getSavedUser,
  saveAuthSession,
} from "@/lib/api";
import type { TokenResponse, User, UserRole } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    role: Exclude<UserRole, "admin">;
    phone?: string;
  }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(() => getSavedUser<User>());
  const [loading, setLoading] = useState<boolean>(!!getAccessToken());

  const logout = useCallback(() => {
    clearAuthSession();
    setUser(null);
  }, []);

  useEffect(() => {
    const onExpired = () => logout();
    window.addEventListener("volterra:auth-expired", onExpired);
    return () => window.removeEventListener("volterra:auth-expired", onExpired);
  }, [logout]);

  useEffect(() => {
    if (!getAccessToken()) {
      setLoading(false);
      return;
    }
    apiFetch<User>("/auth/me")
      .then((u) => {
        setUser(u);
      })
      .catch(() => {
        logout();
      })
      .finally(() => setLoading(false));
  }, [logout]);

  const login = useCallback(async (email: string, password: string) => {
    const session = await apiFetch<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    saveAuthSession(session);
    setUser(session.user);
  }, []);

  const register = useCallback(
    async (payload: {
      email: string;
      full_name: string;
      password: string;
      role: Exclude<UserRole, "admin">;
      phone?: string;
    }) => {
      const session = await apiFetch<TokenResponse>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      saveAuthSession(session);
      setUser(session.user);
    },
    []
  );

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
