import { AuthContext } from "./auth";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, testerTokenStore, tokenStore, UNAUTHORIZED_EVENT, type User } from "./api";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  // no saved token: signed out from the first render, nothing to check
  const [loading, setLoading] = useState(() => !!tokenStore.get());
  const [unreachable, setUnreachable] = useState(false);

  // Asks the server who holds the saved token. State changes only once the answer arrives, and only if the token
  // is still the one that was asked about: a late answer for an earlier session must not replace the current user.
  const checkSession = useCallback(() => {
    const askedWith = tokenStore.get();
    const current = () => tokenStore.get() === askedWith;
    return api<User>("/api/me")
      .then(
        (me) => {
          if (!current()) return;
          setUser(me);
          setUnreachable(false);
        },
        (e: unknown) => {
          if (!current()) return;
          // Only a refused session signs the user out. No network or a server fault keeps the session for a retry.
          if (e instanceof ApiError && (e.status === 401 || e.status === 403)) {
            setUser(null);
            setUnreachable(false);
          } else {
            setUnreachable(true);
          }
        },
      )
      .finally(() => setLoading(false));
  }, []);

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
    const askedWith = tokenStore.get();
    const res = await api<{ token: string; user: User }>("/api/testing/view-as", { method: "POST", json: { role } });
    if (!askedWith || tokenStore.get() !== askedWith) return; // signed out or switched while the request was open
    if (user?.role === "tester") testerTokenStore.set(askedWith);
    tokenStore.set(res.token);
    setUser(res.user);
  };

  const backToTester = async () => {
    const own = testerTokenStore.get();
    if (!own) return;
    tokenStore.set(own);
    testerTokenStore.clear();
    const me = await api<User>("/api/me");
    if (tokenStore.get() === own) setUser(me);
  };

  return <AuthContext.Provider value={{ user, loading, unreachable, login, signInWith, logout, refresh, testerMode, viewAs, backToTester }}>
    {children}</AuthContext.Provider>;
}
