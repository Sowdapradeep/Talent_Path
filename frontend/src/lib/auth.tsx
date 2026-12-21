import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, ApiError, testerTokenStore, tokenStore, UNAUTHORIZED_EVENT, type User } from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  /** Signed in, but TalentPath could not be reached to check the session (no network or the server is down). */
  unreachable: boolean;
  login: (email: string, password: string, otp?: string) => Promise<void>;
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
  // no saved token: signed out from the first render, nothing to check
  const [loading, setLoading] = useState(() => !!tokenStore.get());
  const [unreachable, setUnreachable] = useState(false);

  // Asks the server who holds the saved token. State changes only once the answer arrives.
  const checkSession = useCallback(() =>
    api<User>("/api/me").then(
      (me) => {
        setUser(me);
        setUnreachable(false);
      },
      (e) => {
        // Only a refused session signs the user out. No network or a server fault keeps the session for a retry.
        if (e instanceof ApiError && (e.status === 401 || e.status === 403)) {
          setUser(null);
          setUnreachable(false);
        } else {
          setUnreachable(true);
        }
      },
    ).finally(() => setLoading(false)), []);

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null);
      setLoading(false);
      return;
    }
    await checkSession();
  }, [checkSession]);

  useEffect(() => {
    if (tokenStore.get()) void checkSession();
  }, [checkSession]);

  // An expired or revoked token anywhere in the app returns the user to sign-in.
  useEffect(() => {
    const onUnauthorized = () => setUser(null);
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, []);

  const login = async (email: string, password: string, otp?: string) => {
    const res = await api<{ token: string; user: User }>("/api/auth/login", { method: "POST", json: { email, password, otp } });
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
    const token = tokenStore.get();
    if (token) void fetch("/api/passport/sign-out",{method:"POST",headers:{Authorization:"Bearer "+token},keepalive:true}).catch(()=>{});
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

  return <AuthContext.Provider value={{ user, loading, unreachable, login, signInWith, logout, refresh, testerMode, viewAs, backToTester }}>
    {children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

/** Small data hook: load(path) with reload. A response for a path that is no longer current is ignored. */
export function useApi<T>(path: string | null, deps: ReadonlyArray<string | number | boolean | null | undefined> = []) {
  // deps are plain values (ids, paths), so their JSON text is a stable key for reloading
  const depsKey = JSON.stringify(deps);
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(!!path);
  const latest = useRef(0);
  // A new path (e.g. /people/1 -> /people/2) must not show the previous path's data or error while it loads.
  const [shownPath, setShownPath] = useState(path);
  const [shownDeps, setShownDeps] = useState(depsKey);
  if (shownPath !== path) {
    setShownPath(path);
    setData(null);
    setError(null);
    setLoading(!!path);
  }
  if (shownDeps !== depsKey) {
    // same path, new deps: keep the data on screen while it reloads
    setShownDeps(depsKey);
    setLoading(!!path);
  }
  // fetch sets state only after the response, so the effect below never updates state synchronously
  const fetchLatest = useCallback((): Promise<void> => {
    const call = ++latest.current; // a request still in flight for an older path or deps is ignored
    if (!path) return Promise.resolve();
    return api<T>(path).then(
      (out) => {
        if (call !== latest.current) return;
        setData(out);
        setError(null);
        setLoading(false);
      },
      (e) => {
        if (call !== latest.current) return;
        setError(e);
        setLoading(false);
      },
    );
  }, [path]);
  // deps are the reload trigger: a change in them loads the same path again
  useEffect(() => {
    void fetchLatest();
  }, [fetchLatest, depsKey]);
  const reload = useCallback(async () => {
    setLoading(!!path);
    await fetchLatest();
  }, [path, fetchLatest]);
  return { data, error, loading, reload, setData };
}
