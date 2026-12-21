// Typed fetch wrapper for the TalentPath API. The JWT is kept in localStorage.

export type Role = "student" | "mentor" | "associate" | "manager" | "admin" | "tester";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
  college_id: number | null;
  department: string | null;
  employee_id: string | null;
  bench_days: number | null;
  interests: string[];
  career_goal: string | null;
  daily_learning_hours: number;
  is_synthetic: boolean;
  avatar?: string | null;
  [key: string]: unknown;
}

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

const TOKEN_KEY = "talentpath.token";
export const UNAUTHORIZED_EVENT = "talentpath:unauthorized";
/** While a tester is viewing as a test account, their own sign-in is kept here to switch back. */
const TESTER_KEY = "talentpath.tester_token";
export const testerTokenStore = {
  get: () => localStorage.getItem(TESTER_KEY),
  set: (t: string) => localStorage.setItem(TESTER_KEY, t),
  clear: () => localStorage.removeItem(TESTER_KEY),
};

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  const res = await fetch(path, { ...init, headers, body });
  if (!res.ok) {
    let code = "error";
    let message = res.statusText;
    try {
      const data = await res.json();
      code = data.error ?? code;
      message = data.message ?? message;
    } catch {
      /* not JSON */
    }
    if (res.status === 401 && token) {
      tokenStore.clear();
      testerTokenStore.clear();
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)); // AuthProvider signs the user out
    }
    throw new ApiError(res.status, code, message);
  }
  return (res.status === 204 ? null : await res.json()) as T;
}

export const levelName = ["No knowledge", "Awareness", "Working knowledge", "Practitioner", "Expert"];
