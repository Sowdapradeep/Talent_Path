import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, testerTokenStore, tokenStore, UNAUTHORIZED_EVENT, type User } from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signInWith: (token: string, user: User) => void;
  logout: () => void;
  refresh: () => Promise<void>;
  /** A tester, or a tester viewing as a test account: shows the View as switch and the Report issue button. */
  testerMode: boolean;
  viewAs: (role: string) => Promise<void>;
  backToTester: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      setUser(await api<User>("/api/me"));
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // An expired or revoked token anywhere in the app returns the user to sign-in.
  useEffect(() => {
    const onUnauthorized = () => setUser(null);
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api<{ token: string; user: User }>("/api/auth/login", { method: "POST", json: { email, password } });
    testerTokenStore.clear();
    tokenStore.set(res.token);
    setUser(res.user);
  };

  const signInWith = (token: string, u: User) => {
    testerTokenStore.clear();
    tokenStore.set(token);
    setUser(u);
  };

  const logout = () => {
    tokenStore.clear();
    testerTokenStore.clear();
    setUser(null);
  };

  const testerMode = !!user && (user.role === "tester" || !!testerTokenStore.get());

  const viewAs = async (role: string) => {
    const res = await api<{ token: string; user: User }>("/api/testing/view-as", { method: "POST", json: { role } });
    if (user?.role === "tester") testerTokenStore.set(tokenStore.get() ?? "");
    tokenStore.set(res.token);
    setUser(res.user);
  };

  const backToTester = async () => {
    const own = testerTokenStore.get();
    if (!own) return;
    tokenStore.set(own);
    testerTokenStore.clear();
    setUser(await api<User>("/api/me"));
  };

  return <AuthContext.Provider value={{ user, loading, login, signInWith, logout, refresh, testerMode, viewAs, backToTester }}>
    {children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

/** Small data hook: load(path) with reload. A response for a path that is no longer current is ignored. */
export function useApi<T>(path: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(!!path);
  const latest = useRef(0);
  // A new path (e.g. /people/1 -> /people/2) must not show the previous path's data or error while it loads.
  const [shownPath, setShownPath] = useState(path);
  if (shownPath !== path) {
    setShownPath(path);
    setData(null);
    setError(null);
    setLoading(!!path);
  }
  const load = useCallback(async () => {
    if (!path) {
      ++latest.current; // a request still in flight for the old path is ignored
      setLoading(false);
      return;
    }
    const call = ++latest.current;
    setLoading(true);
    try {
      const out = await api<T>(path);
      if (call !== latest.current) return;
      setData(out);
      setError(null);
    } catch (e) {
      if (call !== latest.current) return;
      setError(e);
    } finally {
      if (call === latest.current) setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);
  useEffect(() => {
    void load();
  }, [load]);
  return { data, error, loading, reload: load, setData };
}
