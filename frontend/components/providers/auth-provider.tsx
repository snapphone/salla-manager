"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

export type StaffUser = {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_platform_admin: boolean;
};

type TokenResponse = {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: StaffUser;
};

type AuthContextValue = {
  user: StaffUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  apiFetch: (path: string, init?: RequestInit) => Promise<Response>;
};

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:18088/api/v1"
).replace(/\/$/, "");

const AuthContext = createContext<AuthContextValue | null>(null);

function endpoint(path: string) {
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

async function responseMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string; message?: string };
    return payload.detail || payload.message || `Request failed (${response.status})`;
  } catch {
    return `Request failed (${response.status})`;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<StaffUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const refreshPromise = useRef<Promise<TokenResponse | null> | null>(null);

  const refreshSession = useCallback(async (): Promise<TokenResponse | null> => {
    const pending =
      refreshPromise.current ??
      (refreshPromise.current = (async () => {
        try {
          const response = await fetch(endpoint("/auth/refresh"), {
            method: "POST",
            credentials: "include",
            cache: "no-store",
          });
          if (!response.ok) return null;
          return (await response.json()) as TokenResponse;
        } catch {
          return null;
        }
      })());

    try {
      const session = await pending;
      setAccessToken(session?.access_token ?? null);
      setUser(session?.user ?? null);
      return session;
    } finally {
      if (refreshPromise.current === pending) refreshPromise.current = null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    void refreshSession().finally(() => {
      if (active) setIsLoading(false);
    });
    return () => {
      active = false;
    };
  }, [refreshSession]);

  const login = useCallback(async (email: string, password: string) => {
    const response = await fetch(endpoint("/auth/login"), {
      method: "POST",
      credentials: "include",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!response.ok) throw new Error(await responseMessage(response));
    const session = (await response.json()) as TokenResponse;
    setAccessToken(session.access_token);
    setUser(session.user);
  }, []);

  const logout = useCallback(async () => {
    try {
      await fetch(endpoint("/auth/logout"), {
        method: "POST",
        credentials: "include",
        cache: "no-store",
      });
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  const apiFetch = useCallback(
    async (path: string, init: RequestInit = {}) => {
      const send = (token: string | null) => {
        const headers = new Headers(init.headers);
        if (token) headers.set("Authorization", `Bearer ${token}`);
        return fetch(endpoint(path), {
          ...init,
          headers,
          credentials: "include",
        });
      };

      let response = await send(accessToken);
      if (response.status === 401) {
        const session = await refreshSession();
        if (session) response = await send(session.access_token);
      }
      return response;
    },
    [accessToken, refreshSession],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: Boolean(user && accessToken),
      login,
      logout,
      apiFetch,
    }),
    [user, accessToken, isLoading, login, logout, apiFetch],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
