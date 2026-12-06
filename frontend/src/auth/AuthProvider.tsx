//frontend/src/auth/AuthProvider.tsx
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, clearToken, getMe, getToken, type User } from "../api";
import { AuthContext, type AuthStatus } from "./AuthContext";

// Returns the current user, or null if we can't get one.
// Only a 401 means the token is bad, so only a 401 clears it.
async function fetchUser(): Promise<User | null> {
  try {
    return await getMe();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearToken();
    }
    return null;
  }
}

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>(() =>
    getToken() !== null ? "loading" : "unauthenticated",
  );

  const refreshUser = useCallback(async (): Promise<void> => {
    const currentUser = await fetchUser();
    setUser(currentUser);
    setStatus(currentUser ? "authenticated" : "unauthenticated");
  }, []);

  const logout = useCallback((): void => {
    clearToken();
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  // On page load, if a token is stored, find out who it belongs to.
  useEffect(() => {
    if (getToken() === null) return;

    let cancelled = false;
    async function loadUser(): Promise<void> {
      const currentUser = await fetchUser();
      if (cancelled) return;
      setUser(currentUser);
      setStatus(currentUser ? "authenticated" : "unauthenticated");
    }

    void loadUser();
    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo(
    () => ({ user, status, refreshUser, logout }),
    [user, status, refreshUser, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}