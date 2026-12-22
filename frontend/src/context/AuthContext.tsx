import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import {
  ApiClientError,
  clearSessionTokens,
  registerSessionRefresher,
  setSessionTokens,
} from "@/lib/apiClient";
import {
  loginAccount,
  logoutAccount,
  refreshAuthSession,
  registerAccount,
} from "@/services/authService";
import type { AuthResponse, AuthUser, LoginPayload, RegisterPayload } from "@/types/auth";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthContextValue {
  user: AuthUser | null;
  status: AuthStatus;
  sessionNotice: string | null;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  clearSessionNotice: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);
  const hadActiveSessionRef = useRef(false);

  const applyAuthenticatedSession = useCallback((res: AuthResponse) => {
    setSessionTokens(res.tokens.access_token, res.tokens.csrf_token);
    setUser(res.user);
    setStatus("authenticated");
    setSessionNotice(null);
    hadActiveSessionRef.current = true;
  }, []);

  const clearAuthState = useCallback((notice?: string) => {
    clearSessionTokens();
    setUser(null);
    setStatus("unauthenticated");
    hadActiveSessionRef.current = false;
    if (notice) {
      setSessionNotice(notice);
    }
  }, []);

  const attemptSilentRefresh = useCallback(async (): Promise<boolean> => {
    try {
      const refreshed = await refreshAuthSession();
      applyAuthenticatedSession(refreshed);
      return true;
    } catch (err) {
      const wasActive = hadActiveSessionRef.current;
      const expiredNotice =
        wasActive && err instanceof ApiClientError && err.status === 401
          ? "Your session has expired. Please sign in again."
          : undefined;
      clearAuthState(expiredNotice);
      return false;
    }
  }, [applyAuthenticatedSession, clearAuthState]);

  useEffect(() => {
    registerSessionRefresher(attemptSilentRefresh);
  }, [attemptSilentRefresh]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const refreshed = await refreshAuthSession();
        if (active) {
          applyAuthenticatedSession(refreshed);
        }
      } catch {
        if (active) {
          clearAuthState();
        }
      }
    })();

    return () => {
      active = false;
    };
  }, [applyAuthenticatedSession, clearAuthState]);

  const login = useCallback(
    async (payload: LoginPayload) => {
      const res = await loginAccount(payload);
      applyAuthenticatedSession(res);
    },
    [applyAuthenticatedSession],
  );

  const register = useCallback(
    async (payload: RegisterPayload) => {
      const res = await registerAccount(payload);
      applyAuthenticatedSession(res);
    },
    [applyAuthenticatedSession],
  );

  const logout = useCallback(async () => {
    try {
      await logoutAccount();
    } catch {
      // Clear local in-memory session even if server cookie was already missing/expired.
    } finally {
      clearAuthState();
    }
  }, [clearAuthState]);

  const clearSessionNotice = useCallback(() => {
    setSessionNotice(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      sessionNotice,
      login,
      register,
      logout,
      clearSessionNotice,
    }),
    [user, status, sessionNotice, login, register, logout, clearSessionNotice],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
