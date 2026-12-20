import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "@/services/api";
import { AuthUser } from "@/types";

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const getStorage = () => (typeof window !== "undefined" && typeof window.localStorage?.getItem === "function" ? window.localStorage : null);

  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const raw = getStorage()?.getItem("outcomeiq_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState<string | null>(() => getStorage()?.getItem("outcomeiq_token") ?? null);
  const [loading, setLoading] = useState<boolean>(Boolean(getStorage()?.getItem("outcomeiq_token")));

  const refreshUser = async () => {
    if (!localStorage.getItem("outcomeiq_token")) {
      setLoading(false);
      return;
    }
    try {
      const { data } = await api.get<AuthUser>("/auth/me");
      setUser(data);
      localStorage.setItem("outcomeiq_user", JSON.stringify(data));
    } catch {
      localStorage.removeItem("outcomeiq_token");
      localStorage.removeItem("outcomeiq_user");
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  const login = async (email: string, password: string) => {
    const { data } = await api.post("/auth/login", { email, password });
    localStorage.setItem("outcomeiq_token", data.access_token);
    localStorage.setItem("outcomeiq_user", JSON.stringify(data.user));
    setToken(data.access_token);
    setUser(data.user);
    return data.user as AuthUser;
  };

  const logout = async () => {
    try {
      if (token) await api.post("/auth/logout");
    } catch {
      // Ignore network errors on logout
    }
    localStorage.removeItem("outcomeiq_token");
    localStorage.removeItem("outcomeiq_user");
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
