import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowLeft, Award, FlaskConical, BookOpenText, Inbox, Send, UserRoundSearch, Bot, BriefcaseBusiness, ClipboardCheck, House, Layers, MessageCircleQuestion, Route, WandSparkles, Bell, BookOpen, Briefcase, Building2, ChevronsLeft, ChevronsRight, GraduationCap, LifeBuoy, LogOut, Mail, Menu, Moon, Search, Sun, Target, UserPlus, Users, X, type LucideIcon,
} from "lucide-react";
import { SearchPalette, type SearchTarget } from "@/components/SearchPalette";
import { ReportIssue } from "@/components/testing/ReportIssue";
import { BackToTester } from "@/components/testing/TesterBar";
import { api, tokenStore, type User } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { useTheme, type ThemeChoice } from "@/lib/theme";
import { agentName, describeEvent } from "@/lib/topics";
import { cn } from "@/lib/utils";
import { homePath } from "@/lib/home";
import type { Goal } from "@/types/learning";

interface Notice { id: string; topic: string; payload: Record<string, unknown>; source: string; read?: boolean }

/** Notifications: the newest stored ones (with their read state) when a page opens, then new ones over the WebSocket,
 * which reconnects with backoff if the connection drops. Opening the bell marks them read on the server too, so the
 * count in the corner stays right after a reload. */
function useNotifications() {
  const [items, setItems] = useState<Notice[]>([]);
  const [toasts, setToasts] = useState<Notice[]>([]);
  useEffect(() => {
    let ws: WebSocket | null = null;
    let retry = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;
    const seenIds = new Set<string>(); // recent replay dedupe
    const connect = () => {
      const token = tokenStore.get();
      if (!token || closed) return;
      // Netlify cannot forward WebSockets, so a deployed frontend connects to the backend directly (VITE_WS_URL).
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const base = (import.meta.env.VITE_WS_URL as string | undefined)?.replace(/\/$/, "") || `${proto}://${location.host}/ws`;
      const socket = new WebSocket(base); ws = socket;
      socket.onopen = () => { if (!closed) { socket.send(token); retry = 0; } };
      ws.onmessage = (e) => {
        const n = JSON.parse(e.data) as Notice;
        if (seenIds.has(n.id)) return;
        seenIds.add(n.id);
        if (seenIds.size > 4096) seenIds.delete(seenIds.values().next().value!);
        setItems((prev) => [n, ...prev].slice(0, 30));
        setToasts((prev) => [n, ...prev].slice(0, 3));
        setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== n.id)), 7000);
      };
      ws.onclose = (event) => {
        if (closed || event.code === 4401) return;
        timer = setTimeout(connect, Math.min(30_000, 1000 * 2 ** retry++));
      };
    };
    connect();
    if (tokenStore.get()) {
      void api<Notice[]>("/api/notifications?latest=true").then((stored) => {
        if (closed || !Array.isArray(stored)) return;
        stored.forEach((n) => seenIds.add(n.id));
        // stored come oldest first; anything already received live stays on top
        setItems((prev) => [...prev, ...[...stored].reverse().filter((n) => !prev.some((p) => p.id === n.id))].slice(0, 30));
      }).catch(() => undefined);
    }
    return () => { closed = true; clearTimeout(timer); ws?.close(); };
  }, []);
  return {
    items,
    toasts,
    unread: items.filter((n) => !n.read).length,
    markRead: () => {
      if (items.some((n) => !n.read)) void api("/api/notifications/read", { method: "POST" }).catch(() => undefined);
      setItems((p) => p.map((n) => ({ ...n, read: true })));
    },
    dismiss: (id: string) => setToasts((p) => p.filter((n) => n.id !== id)),
  };
}

function initials(name: string) {
  return name.split(/\s+/).filter((w) => /^[A-Za-z]/.test(w)).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("");
}

type NavItem = { to: string; label: string; icon: LucideIcon; end?: boolean; badge?: "messages" };
type Mode = { id: string; label: string; home: string; icon: LucideIcon; prefixes: string[]; items: NavItem[] };

const PERSONAL: NavItem[] = [
  { to: "/", label: "Overview", icon: House, end: true },
  { to: "/start?tab=role", label: "Explore roles", icon: BriefcaseBusiness },
  { to: "/start?tab=technology", label: "Explore technologies", icon: Layers },
  { to: "/start?tab=recommendation", label: "AI recommendations", icon: WandSparkles },
  { to: "/roadmap", label: "Learning roadmap", icon: Route },
  { to: "/studio", label: "Learning Studio", icon: BookOpenText },
  { to: "/assessment", label: "Assessment & viva", icon: ClipboardCheck },
  { to: "/skills", label: "My skills", icon: Award },
  { to: "/messages", label: "Messages", icon: Inbox, end: true, badge: "messages" },
  { to: "/queries", label: "Help & queries", icon: MessageCircleQuestion },
];

/** Messaging the people you manage and following up on those who have stalled (admins, managers, mentors). */
const REACH_OUT: NavItem[] = [
  { to: "/follow-up", label: "Follow-up", icon: UserRoundSearch },
  { to: "/messages/send", label: "Send a message", icon: Send },
  { to: "/messages/sent", label: "Sent messages", icon: Mail },
];
const REACH_PREFIXES = ["/follow-up", "/messages/send", "/messages/sent"];

/** The modes a role can switch between (Section 4.2): everyone learns; mentors and managers also monitor. */
function modesFor(user: User): Mode[] {
  const personal: Mode = { id: "learning", label: "Personal learning", home: "/", icon: GraduationCap, prefixes: [], items: PERSONAL };
  if (user.role === "admin") {
    return [
      {
        id: "access", label: "Access management", home: "/people", icon: Users, prefixes: ["/people"],
        items: [{ to: "/people", label: "Invite & colleges", icon: UserPlus, end: true },
        { to: "/people/invites", label: "Invites", icon: Mail },
        { to: "/people/directory", label: "People", icon: Users }]
      },
      {
        id: "helpdesk", label: "Help desk", home: "/queries", icon: LifeBuoy, prefixes: ["/queries"],
        items: [{ to: "/queries", label: "Queries", icon: MessageCircleQuestion }]
      },
      { id: "reach", label: "Messages & follow-up", home: "/follow-up", icon: Send, prefixes: ["/messages", ...REACH_PREFIXES],
        items: [{ to: "/messages", label: "Messages", icon: Inbox, end: true, badge: "messages" }, ...REACH_OUT] },
      {
        id: "agents", label: "Agent activity", home: "/activity", icon: Bot, prefixes: ["/activity"],
        items: [{ to: "/activity", label: "Agent activity", icon: Bot }]
      },
      {
        id: "catalog", label: "AI catalog review", home: "/catalog-review", icon: WandSparkles, prefixes: ["/catalog-review"],
        items: [{ to: "/catalog-review", label: "AI-created items", icon: WandSparkles }]
      },
    ];
  }
  if (user.role === "tester") {
    return [{
      id: "testing", label: "Testing", home: "/testing", icon: FlaskConical, prefixes: ["/testing", "/queries"],
      items: [{ to: "/testing", label: "Choose a view", icon: FlaskConical },
      { to: "/queries", label: "My reports", icon: MessageCircleQuestion }]
    }];
  }
  if (user.role === "mentor") {
    return [personal, {
      id: "college", label: "College monitoring", home: "/college", icon: Building2, prefixes: ["/college", "/people", ...REACH_PREFIXES],
      items: [{ to: "/college", label: "College overview", icon: Building2, end: true },
      { to: "/people", label: "Invite students", icon: UserPlus, end: true },
      { to: "/people/invites", label: "Invites", icon: Mail },
      { to: "/people/directory", label: "My students", icon: Users }, ...REACH_OUT]
    }];
  }
  if (user.role === "manager") {
    return [
      personal,
      {
        id: "academic", label: "Academic analytics", home: "/manager/academic", icon: BookOpen, prefixes: ["/manager/academic", "/college"],
        items: [{ to: "/manager/academic", label: "College comparison", icon: BookOpen }, { to: "/college", label: "College drill-down", icon: Building2, end: true }]
      },
      {
        id: "associates", label: "Associate analytics", home: "/manager/associates", icon: Users, prefixes: ["/manager/associates"],
        items: [{ to: "/manager/associates", label: "Associate directory", icon: Users }]
      },
      {
        id: "projects", label: "Project talent selection", home: "/manager/projects", icon: Briefcase, prefixes: ["/manager/projects"],
        items: [{ to: "/manager/projects", label: "Projects & candidates", icon: Briefcase }]
      },
      {
        id: "mentors", label: "People access", home: "/people", icon: UserPlus, prefixes: ["/people", ...REACH_PREFIXES],
        items: [{ to: "/people", label: "Invite people", icon: UserPlus, end: true },
        { to: "/people/invites", label: "Invites", icon: Mail },
        { to: "/people/directory", label: "Associates & mentors", icon: Users }, ...REACH_OUT]
      },
    ];
  }
  return [personal];
}

const THEME_NEXT: Record<ThemeChoice, ThemeChoice> = { light: "dark", dark: "light" };
// the icon shows what the button switches to: a moon in light mode, a sun in dark mode
const THEME_ICON: Record<ThemeChoice, LucideIcon> = { light: Moon, dark: Sun };

export function Layout() {
  const { user, logout, testerMode } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  // a new page fades in (opacity only, so fixed screens such as the proctored test are not moved)
  const mainRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    mainRef.current?.animate?.([{ opacity: 0.35 }, { opacity: 1 }], { duration: 220, easing: "ease-out" });
  }, [location.pathname]);
  const notes = useNotifications();
  const theme = useTheme();
  const learner = !!user && user.role !== "admin" && user.role !== "tester";
  const goals = useApi<Goal[]>(learner ? "/api/goals" : null, [location.pathname]);
  // Everyone with a Messages inbox (all but testers): announcements plus conversations.
  const unreadMessages = useApi<{ unread: number }>(user && user.role !== "tester" ? "/api/messages/unread" : null, [location.pathname]);
  const unread = user?.message_alerts === false ? 0 : unreadMessages.data?.unread ?? 0;
  // keep the Messages badge current without a page change: on a live message event, every 30 s, and on return to the tab
  const reloadUnread = unreadMessages.reload;
  const latestTopic = notes.items[0]?.topic;
  const latestId = notes.items[0]?.id;
  useEffect(() => {
    if (latestTopic === "chat.message" || latestTopic === "message.received") void reloadUnread();
  }, [latestId, latestTopic, reloadUnread]);
  useEffect(() => {
    if (!user || user.role === "tester") return;
    const tick = () => { if (!document.hidden) void reloadUnread(); };
    const timer = setInterval(tick, 30_000);
    window.addEventListener("focus", tick);
    return () => { clearInterval(timer); window.removeEventListener("focus", tick); };
  }, [user, reloadUnread]);
  // the badge pulses for a moment when the count goes up, and the tab title shows it too
  const [lastUnread, setLastUnread] = useState(unread);
  const [pulse, setPulse] = useState(false);
  if (unread !== lastUnread) { setLastUnread(unread); if (unread > lastUnread) setPulse(true); }
  useEffect(() => { if (!pulse) return; const t = setTimeout(() => setPulse(false), 2400); return () => clearTimeout(t); }, [pulse]);
  useEffect(() => {
    const base = document.title.replace(/^\(\d+\+?\) /, "");
    document.title = unread > 0 ? `(${unread > 99 ? "99+" : unread}) ${base}` : base;
  }, [unread, location.pathname]);
  const [drawer, setDrawer] = useState(false);
  const [bell, setBell] = useState(false);
  const [search, setSearch] = useState(false);
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("talentpath.sidebar") === "collapsed");

  // In a Studio topic the sidebar folds to an icon rail so the workspace gets the width; it can be opened for this visit.
  const [peek, setPeek] = useState(false);
  // a new page closes the drawer, the bell list and the opened rail (adjusted during render, not in an effect)
  const route = location.pathname + location.search;
  const [shownRoute, setShownRoute] = useState(route);
  if (shownRoute !== route) {
    setShownRoute(route);
    setDrawer(false); setBell(false); setPeek(false);
  }
  useEffect(() => { localStorage.setItem("talentpath.sidebar", collapsed ? "collapsed" : "open"); }, [collapsed]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setSearch(true); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  useEffect(() => {
    if (!bell) return;
    const onDown = (e: MouseEvent) => { if (!(e.target as Element).closest?.("[data-bell]")) setBell(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setBell(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [bell]);
  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setDrawer(false); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [drawer]);

  const modes = useMemo(() => (user ? modesFor(user) : []), [user]);
  const pages: SearchTarget[] = useMemo(
    () => modes.flatMap((m) => m.items.map((i) => ({ label: i.label, hint: m.label, to: i.to, kind: "page" as const }))),
    [modes],
  );
  if (!user) return null;

  const path = location.pathname;
  const mode = modes.find((m) => m.prefixes.some((p) => path === p || path.startsWith(`${p}/`))) ?? modes[0]!;
  const isActive = (item: NavItem) => {
    const [p, qs] = item.to.split("?");
    if (qs) return path === p && location.search.includes(qs);
    if (p === "/start") return path === p && !location.search.includes("tab=");
    return item.end ? path === p : path === p || path.startsWith(`${p}/`);
  };
  const goalList = goals.data ?? [];
  const goalLabel = goalList.length ? goalList.map((g) => g.label).join(", ") : null;
  const ThemeIcon = THEME_ICON[theme.choice];
  const signOut = () => { logout(); navigate("/login"); };

  const navList = (compact: boolean) => (
    <nav className="relative flex-1 overflow-y-auto" aria-label={mode.label}>
      <NavHighlight watch={location.pathname + location.search + mode.id + String(compact)} />
      {modes.length > 1 && !compact && <div className="mb-1 px-2.5 text-xs font-semibold uppercase tracking-wide text-slate-500">{mode.label}</div>}
      {mode.items.map((l) => (
        <Link key={l.to} to={l.to} title={l.label} aria-current={isActive(l) ? "page" : undefined}
          className={cn(
            "relative flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
            compact && "justify-center px-0",
            // the active background is the sliding NavHighlight behind the links
            isActive(l) ? "font-medium text-brand-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
          )}>
          <span className="relative shrink-0">
            <l.icon size={17} aria-hidden />
            {l.badge === "messages" && unread > 0 && compact && <span className={cn("absolute -right-1 -top-1 h-2 w-2 rounded-full bg-red-500", pulse && "tp-ping")} aria-hidden />}
          </span>
          {!compact && <span className="truncate">{l.label}</span>}
          {l.badge === "messages" && unread > 0 && !compact && (
            <span className={cn("ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-semibold leading-5 text-white", pulse && "tp-ping")} data-testid="messages-badge" aria-label={`${unread} unread`}>{unread > 99 ? "99+" : unread}</span>
          )}
          {compact && <span className="sr-only">{l.label}{l.badge === "messages" && unread > 0 ? `, ${unread} unread` : ""}</span>}
        </Link>
      ))}
    </nav>
  );

  const brand = (compact: boolean) => (
    <Link to={homePath(user?.role)} aria-label={compact ? "TalentPath home" : undefined} data-testid="brand-home"
      onClick={() => setDrawer(false)} className={cn("mb-6 flex items-center gap-2 px-2.5", compact && "justify-center px-0")}>
      <img src="/logo-mark.png" alt="" aria-hidden className={cn("shrink-0 object-contain", compact ? "h-10 w-10" : "h-12 w-12")} />
      {!compact && (
        <div>
          <div className="font-logo text-xl font-bold leading-tight text-[#6E1F6F] dark:text-[#E7B6E8]">TalentPath</div>
          <div className="text-xs text-slate-500">Learn · Adapt · Verify</div>
        </div>
      )}
    </Link>
  );

  const userBlock = (compact: boolean) => (
    <>
      {!compact && <div className="px-2 pb-1"><BackToTester /></div>}
      <div className={cn("flex items-center gap-2.5 border-t border-slate-100 px-2 pt-3", compact && "flex-col px-0")}>
        {compact && <BackToTester compact />}
        <Link to="/profile" onClick={() => setDrawer(false)} title="My profile" data-testid="my-profile"
          className={cn("flex min-w-0 items-center gap-2.5 rounded-md p-1 -m-1 hover:bg-slate-100", compact ? "justify-center" : "flex-1")}>
          {compact && <span className="sr-only">My profile: </span>}
          {user.avatar
            ? <img src={user.avatar} alt="" aria-hidden className="h-9 w-9 shrink-0 rounded-full object-cover" data-testid="sidebar-avatar" />
            : <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-600" aria-hidden>{initials(user.name)}</div>}
          {!compact && (
            <div className="min-w-0 flex-1 text-sm">
              <span className="sr-only">My profile: </span>
              <div className="truncate font-medium">{user.name}</div>
              <div className="text-xs text-slate-500"><span className="capitalize">{user.role}</span>{user.is_synthetic ? " · demo" : ""}</div>
            </div>
          )}
        </Link>
        <button className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900" onClick={signOut} aria-label="Sign out" title="Sign out">
          <LogOut size={16} />
        </button>
      </div>
    </>
  );

  const inStudio = /^\/studio\/./.test(path);
  const rail = inStudio ? !peek : collapsed;
  const toggleRail = () => (inStudio ? setPeek((v) => !v) : setCollapsed((c) => !c));

  const modeSwitch = (compact: boolean) => modes.length > 1 && (
    <nav aria-label="Mode" className={cn("mb-3 space-y-0.5 border-b border-slate-100 pb-3", compact && "flex flex-col items-center")}>
      {!compact && <div className="mb-1 px-2.5 text-xs font-semibold uppercase tracking-wide text-slate-500">Mode</div>}
      {modes.map((m) => (
        <Link key={m.id} to={m.home} title={m.label} aria-current={m.id === mode.id ? "true" : undefined}
          className={cn("flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors",
            compact && "justify-center px-0 py-2 w-10",
            m.id === mode.id ? "bg-slate-100 text-slate-900" : "text-slate-500 hover:bg-slate-50 hover:text-slate-900")}>
          <m.icon size={15} aria-hidden className="shrink-0" />{compact ? <span className="sr-only">{m.label}</span> : <span className="truncate">{m.label}</span>}
        </Link>
      ))}
    </nav>
  );

  const searchButton = (compact: boolean) => (
    <button onClick={() => setSearch(true)} aria-label={compact ? "Search" : undefined} aria-keyshortcuts="Control+K" title="Search (Ctrl+K)"
      className={cn("mb-2 flex h-9 items-center gap-2 rounded-md border border-slate-200 text-sm text-slate-500 hover:bg-slate-50",
        compact ? "mx-auto w-10 justify-center" : "w-full px-2.5")}>
      <Search size={15} aria-hidden className="shrink-0" />
      {!compact && <><span className="flex-1 text-left">Search…</span><kbd className="rounded border border-slate-200 px-1 text-[10px]">Ctrl K</kbd></>}
    </button>
  );

  const goalChip = (compact: boolean) => goalLabel && (
    <Link to="/roadmap" title={`Goals in progress: ${goalLabel}`}
      className={cn("mb-3 flex items-center gap-2 rounded-md border border-slate-200 text-xs text-slate-600 hover:bg-slate-50",
        compact ? "mx-auto h-9 w-10 justify-center" : "px-2.5 py-1.5")}>
      <Target size={14} className="shrink-0 text-brand-600" aria-hidden />
      {compact ? <span className="sr-only">Goals in progress: {goalLabel}</span> : (
        <span className="min-w-0">
          <span className="block text-[10px] uppercase tracking-wide text-slate-500">{goalList.length > 1 ? `${goalList.length} goals in progress` : "Current goal"}</span>
          <span className="block truncate font-medium">{goalLabel}</span>
        </span>
      )}
    </Link>
  );

  const themeButton = (
    <button onClick={(e) => theme.switchTheme(THEME_NEXT[theme.choice], e.currentTarget)} className="rounded-md p-2 text-slate-600 hover:bg-slate-100"
      aria-label={`Switch to ${THEME_NEXT[theme.choice]} theme`} title={`Switch to ${THEME_NEXT[theme.choice]} theme`}>
      <ThemeIcon size={17} />
    </button>
  );

  const bellButton = (popover: string) => (
    <div className="relative" data-bell>
      <button
        className="relative rounded-md p-2 text-slate-600 hover:bg-slate-100"
        aria-label={notes.unread ? `Notifications, ${notes.unread} unread` : "Notifications"}
        title="Notifications"
        data-testid="bell"
        aria-expanded={bell}
        onClick={() => { setBell((b) => !b); notes.markRead(); }}
      >
        <Bell size={17} />
        {notes.unread > 0 && (
          <span className="absolute right-0.5 top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white" data-testid="bell-count">{notes.unread > 99 ? "99+" : notes.unread}</span>
        )}
      </button>
      {bell && (
        <div data-testid="notification-list" className={cn("tp-pop absolute z-50 w-80 max-w-[calc(100vw-1.5rem)] rounded-lg border border-slate-200 bg-surface shadow-lg", popover)}>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5 text-sm">
            <span className="font-semibold">Notifications</span>
            {user?.role === "admin" && <Link to="/activity" className="text-xs text-brand-600 hover:underline">All activity</Link>}
          </div>
          <div className="max-h-96 overflow-y-auto">
            {notes.items.length === 0 && <div className="px-4 py-6 text-center text-sm text-slate-500">No notifications yet. New queries, replies, messages and agent updates show up here.</div>}
            {notes.items.map((n) => {
              const query = n.topic.startsWith("query.") ? Number(n.payload.query_id) : NaN;
              const body = (
                <>
                  <div>{describeEvent(n.topic, n.payload)}</div>
                  <div className="mt-0.5 text-xs text-slate-500">{n.topic.startsWith("query.") ? "Help desk" : n.topic === "chat.message" || n.topic === "message.received" ? "Messages" : agentName(n.source)}</div>
                </>
              );
              return Number.isFinite(query) ? (
                <Link key={n.id} to={`/queries/${query}`} onClick={() => setBell(false)} className="block border-b border-slate-50 px-4 py-2.5 text-sm last:border-0 hover:bg-slate-50">{body}</Link>
              ) : (
                <div key={n.id} className="border-b border-slate-50 px-4 py-2.5 text-sm last:border-0">{body}</div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex h-full">
      <a href="#main" className="sr-only z-[70] rounded-md bg-surface px-3 py-2 text-sm shadow focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>

      {/* Desktop sidebar (collapsible to icons) */}
      <aside data-testid="sidebar" className={cn("hidden shrink-0 flex-col border-r border-slate-200 bg-surface py-4 transition-[width] duration-200 lg:flex", rail ? "w-16 px-2" : "w-56 px-2")}>
        {brand(rail)}
        {modeSwitch(rail)}
        {searchButton(rail)}
        {goalChip(rail)}
        {navList(rail)}
        <div className={cn("mb-2 flex items-center gap-1", rail ? "flex-col" : "px-0.5")}>
          {themeButton}
          {bellButton("bottom-0 left-full ml-2")}
          <button onClick={toggleRail} aria-label={rail ? "Expand sidebar" : "Collapse sidebar"} title={rail ? "Expand sidebar" : "Collapse sidebar"}
            className={cn("flex items-center gap-1.5 rounded-md p-2 text-xs text-slate-500 hover:bg-slate-100", !rail && "ml-auto")}>
            {rail ? <ChevronsRight size={16} /> : <><ChevronsLeft size={16} /> Collapse</>}
          </button>
        </div>
        {userBlock(rail)}
      </aside>

      {/* Mobile drawer */}
      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="tp-overlay absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={() => setDrawer(false)} />
          <aside className="tp-slide-in absolute inset-y-0 left-0 flex w-64 max-w-[85%] flex-col bg-surface px-2 py-5 shadow-xl">
            <button className="absolute right-3 top-4 rounded-md p-1.5 text-slate-500 hover:bg-slate-100" onClick={() => setDrawer(false)} aria-label="Close navigation"><X size={18} /></button>
            {brand(false)}
            {modeSwitch(false)}
            {goalChip(false)}
            {navList(false)}
            {userBlock(false)}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Phones and tablets only: on wide screens everything lives in the sidebar. */}
        <header className="flex h-14 shrink-0 items-center gap-1 border-b border-slate-200 bg-surface px-3 sm:px-4 lg:hidden">
          <button className="rounded-md p-2 text-slate-600 hover:bg-slate-100" onClick={() => setDrawer(true)} aria-label="Open navigation"><Menu size={20} /></button>
          <Link to={homePath(user?.role)} data-testid="brand-home-mobile" className="flex items-center gap-1.5 rounded-md"><img src="/logo-mark.png" alt="" aria-hidden className="h-9 w-9 object-contain" /><span className="font-logo text-lg font-bold text-[#6E1F6F] dark:text-[#E7B6E8]">TalentPath</span></Link>
          <button onClick={() => setSearch(true)} aria-label="Search" aria-keyshortcuts="Control+K" className="ml-auto rounded-md p-2 text-slate-600 hover:bg-slate-100"><Search size={18} /></button>
          {themeButton}
          {!drawer && bellButton("right-0 mt-2")}
        </header>
        <main id="main" ref={mainRef} className="min-h-0 flex-1 overflow-auto" tabIndex={-1}>
          <Outlet />
        </main>
      </div>

      <SearchPalette open={search} onClose={() => setSearch(false)} pages={pages} learning={learner} />
      <ReportIssue />

      <div className={cn("pointer-events-none fixed right-4 top-16 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2 sm:top-auto [&>*:not(:first-child)]:hidden sm:[&>*:not(:first-child)]:flex", testerMode ? "sm:bottom-20" : "sm:bottom-4")} aria-live="polite">
        {user?.learning_alerts !== false && notes.toasts.map((n) => (
          <div key={n.id} className="pointer-events-auto flex items-start gap-3 rounded-lg border border-slate-200 bg-surface p-2.5 text-sm shadow-lg sm:p-3">
            <Bell size={16} className="mt-0.5 shrink-0 text-brand-600" aria-hidden />
            <div className="flex-1">
              <div>{describeEvent(n.topic, n.payload)}</div>
              <div className="mt-0.5 hidden text-xs text-slate-500 sm:block">via {agentName(n.source)} · A2A event {n.topic}</div>
            </div>
            <button onClick={() => notes.dismiss(n.id)} aria-label="Dismiss" className="text-slate-500 hover:text-slate-700"><X size={14} /></button>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Page title bar. `back` adds a Back button: it returns to the previous screen in this tab,
 * or to the given path when the page was opened directly.
 */
export function PageHeader({ title, subtitle, action, back }: { title: string; subtitle?: string; action?: React.ReactNode; back?: string }) {
  const navigate = useNavigate();
  useEffect(() => {
    document.title = `${title} · TalentPath`;
  }, [title]);
  const goBack = () => {
    if (back && (window.history.state?.idx ?? 0) > 0) navigate(-1);
    else if (back) navigate(back);
  };
  return (
    <div className="flex flex-col gap-2 border-b border-slate-200 bg-surface px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-8">
      <div className="flex min-w-0 items-center gap-3">
        {back && (
          <button onClick={goBack} aria-label="Back" title="Back" data-testid="page-back"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-slate-200 text-slate-600 hover:bg-slate-50 hover:text-slate-900">
            <ArrowLeft size={16} />
          </button>
        )}
        <div className="min-w-0">
          <h1 className="truncate font-heading text-lg font-bold leading-tight">{title}</h1>
          {subtitle && <p className="mt-0.5 max-w-3xl text-xs text-slate-500 sm:text-sm">{subtitle}</p>}
        </div>
      </div>
      {action && <div className="flex shrink-0 flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

/** Standard page body padding, narrower on phones. */
export const pageBody = "space-y-6 p-4 sm:p-8";

/** The active sidebar item's background, sliding from item to item (placed inside the nav, behind the links). */
function NavHighlight({ watch }: { watch: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [box, setBox] = useState<{ top: number; height: number } | null>(null);
  useLayoutEffect(() => {
    const place = () => {
      const active = ref.current?.parentElement?.querySelector<HTMLElement>('[aria-current="page"]');
      setBox(active ? { top: active.offsetTop, height: active.offsetHeight } : null);
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [watch]);
  return (
    <span ref={ref} aria-hidden data-testid="nav-highlight"
      className={cn("pointer-events-none absolute inset-x-0 rounded-md bg-brand-50 transition-[top,height,opacity] duration-300 ease-out",
        !box && "opacity-0")}
      style={box ? { top: box.top, height: box.height } : { top: 0, height: 0 }} />
  );
}
