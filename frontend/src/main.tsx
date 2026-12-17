import { Component, lazy, StrictMode, Suspense, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import "./index.css";
import { AuthProvider, useAuth } from "@/lib/auth";
import { Layout } from "@/components/Layout";
import { ToastProvider } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { PageSkeleton } from "@/components/ui/primitives";
import { BrandLoader } from "@/components/BrandLoader";
import LoginPage from "@/pages/LoginPage";
import DashboardPage from "@/pages/DashboardPage";
const InvitePage = lazyPage(() => import("@/pages/access/InvitePage"));
const ForgotPage = lazyPage(() => import("@/pages/access/ForgotPage"));
const ResetPage = lazyPage(() => import("@/pages/access/ResetPage"));
const PrivacyPage = lazyPage(() => import("@/pages/access/PrivacyPage"));
const PeoplePage = lazyPage(() => import("@/pages/access/PeoplePage"));
const PersonPage = lazyPage(() => import("@/pages/access/PersonPage"));
const TestingPage = lazyPage(() => import("@/pages/TestingPage"));
const QueriesPage = lazyPage(() => import("@/pages/access/QueriesPage"));
const CatalogReviewPage = lazyPage(() => import("@/pages/access/CatalogReviewPage"));
const MessagesPage = lazyPage(() => import("@/pages/access/MessagesPage"));
const SendMessagePage = lazyPage(() => import("@/pages/access/MessagesPage").then((m) => ({ default: m.SendMessagePage })));
const SentMessagesPage = lazyPage(() => import("@/pages/access/MessagesPage").then((m) => ({ default: m.SentMessagesPage })));
const FollowUpPage = lazyPage(() => import("@/pages/access/FollowUpPage"));
const QueryDetailPage = lazyPage(() => import("@/pages/access/QueriesPage").then((m) => ({ default: m.QueryDetailPage })));

// Screens other than sign-in and the dashboard load on first visit, so the Monaco editor
// and most of the chart code are not in the first download.
const StartLearningPage = lazyPage(() => import("@/pages/StartLearningPage"));
const DiagnosticPage = lazyPage(() => import("@/pages/DiagnosticPage"));
const CheckPage = lazyPage(() => import("@/pages/CheckPage"));
const RoadmapPage = lazyPage(() => import("@/pages/RoadmapPage"));
const StudioPage = lazyPage(() => import("@/features/studio/StudioPage"));
const StudioLauncher = lazyPage(() => import("@/features/studio/StudioLauncher"));
const ActivityPage = lazyPage(() => import("@/pages/ActivityPage"));
const AssessmentPage = lazyPage(() => import("@/pages/AssessmentPage"));
const VivaPage = lazyPage(() => import("@/features/viva/VivaPage"));
const ProfilePage = lazyPage(() => import("@/pages/ProfilePage"));
const CollegePage = lazyPage(() => import("@/pages/CollegePage"));
const StudentDetailPage = lazyPage(() => import("@/pages/StudentDetailPage"));
const AcademicPage = lazyPage(() => import("@/pages/manager/AcademicPage"));
const AssociatesPage = lazyPage(() => import("@/pages/manager/AssociatesPage"));
const ProjectsPage = lazyPage(() => import("@/pages/manager/ProjectsPage"));

// After a new deployment, a tab opened earlier still asks for the old screen files, which no longer exist.
// Reload once to pick up the new version (the flag stops a reload loop if the file is really missing).
const RELOAD_KEY = "talentpath.reloaded-for-update";
const isUpdateError = (e: unknown) =>
  /dynamically imported module|Importing a module script failed|error loading dynamically imported module/i
    .test(String((e as Error)?.message ?? e));
function reloadForUpdate(): boolean {
  if (sessionStorage.getItem(RELOAD_KEY)) return false;
  sessionStorage.setItem(RELOAD_KEY, "1");
  window.location.reload();
  return true;
}
window.addEventListener("vite:preloadError", (event) => { if (reloadForUpdate()) event.preventDefault(); });

function lazyPage<T extends ComponentType<any>>(load: () => Promise<{ default: T }>) {
  return lazy(() => load().then((m) => { sessionStorage.removeItem(RELOAD_KEY); return m; }).catch((err) => {
    if (isUpdateError(err) && reloadForUpdate()) return new Promise<never>(() => {});
    throw err;
  }));
}

/** Keeps one broken screen from blanking the whole app. */
class ErrorBoundary extends Component<{ children: ReactNode; resetKey: string }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  componentDidUpdate(prev: { resetKey: string }) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }
  render() {
    if (!this.state.error) return this.props.children;
    if (isUpdateError(this.state.error)) {
      return (
        <div className="mx-auto max-w-lg p-8 text-center" role="alert">
          <h1 className="font-heading text-lg font-bold">TalentPath has been updated</h1>
          <p className="mt-2 text-sm text-slate-500">Reload the page to open the latest version. Your work is saved.</p>
          <div className="mt-4 flex justify-center gap-2">
            <Button onClick={() => { sessionStorage.removeItem(RELOAD_KEY); window.location.reload(); }}>Reload</Button>
          </div>
        </div>
      );
    }
    return (
      <div className="mx-auto max-w-lg p-8 text-center" role="alert">
        <h1 className="font-heading text-lg font-bold">Something went wrong on this screen</h1>
        <p className="mt-2 text-sm text-slate-500">{this.state.error.message}</p>
        <div className="mt-4 flex justify-center gap-2">
          <Button onClick={() => this.setState({ error: null })}>Try again</Button>
          <Link to="/"><Button variant="outline">Go to dashboard</Button></Link>
        </div>
      </div>
    );
  }
}

function Screen({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <ErrorBoundary resetKey={pathname}>
      <Suspense fallback={<div className="p-4 sm:p-8"><PageSkeleton /></div>}>{children}</Suspense>
    </ErrorBoundary>
  );
}

function NotFound() {
  return (
    <div className="mx-auto max-w-lg p-8 text-center">
      <h1 className="font-heading text-lg font-bold">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500">This address does not match any TalentPath screen.</p>
      <Link to="/"><Button className="mt-4">Go to dashboard</Button></Link>
    </div>
  );
}

function Protected() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <BrandLoader />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Layout />;
}

const s = (el: ReactNode) => <Screen>{el}</Screen>;

/** The loading screen stays for at least 2 seconds when the site is opened (counted from the first paint
 * of the page, so a slow network does not add to it). Moving between screens afterwards is not delayed. */
const SPLASH_MS = 2000;
function Splash({ children }: { children: ReactNode }) {
  const [done, setDone] = useState(() => performance.now() >= SPLASH_MS);
  useEffect(() => {
    if (done) return;
    const t = window.setTimeout(() => setDone(true), SPLASH_MS - performance.now());
    return () => window.clearTimeout(t);
  }, [done]);
  return done ? <>{children}</> : <BrandLoader />;
}

/** Administrators manage access and do not learn here, so their home is People & access; a tester's is Testing. */
function Home() {
  const { user } = useAuth();
  if (user?.role === "admin") return <Navigate to="/people" replace />;
  if (user?.role === "tester") return <Navigate to="/testing" replace />;
  return <DashboardPage />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <ToastProvider>
        <Splash>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/invite/:token" element={s(<InvitePage />)} />
            <Route path="/forgot" element={s(<ForgotPage />)} />
            <Route path="/reset/:token" element={s(<ResetPage />)} />
            <Route path="/privacy" element={s(<PrivacyPage />)} />
            <Route element={<Protected />}>
              <Route index element={s(<Home />)} />
              <Route path="people" element={s(<PeoplePage view="invite" />)} />
              <Route path="people/invites" element={s(<PeoplePage key="invites" view="invites" />)} />
              <Route path="people/directory" element={s(<PeoplePage key="people" view="people" />)} />
              <Route path="people/:id" element={s(<PersonPage />)} />
              <Route path="profile" element={s(<PersonPage />)} />
              <Route path="queries" element={s(<QueriesPage />)} />
              <Route path="testing" element={s(<TestingPage />)} />
              <Route path="catalog-review" element={s(<CatalogReviewPage />)} />
              <Route path="messages" element={s(<MessagesPage />)} />
              <Route path="messages/send" element={s(<SendMessagePage />)} />
              <Route path="messages/sent" element={s(<SentMessagesPage />)} />
              <Route path="follow-up" element={s(<FollowUpPage />)} />
              <Route path="queries/:id" element={s(<QueryDetailPage />)} />
              <Route path="start" element={s(<StartLearningPage />)} />
              <Route path="diagnostic/:id" element={s(<DiagnosticPage />)} />
              <Route path="check/:id" element={s(<CheckPage />)} />
              <Route path="roadmap" element={s(<RoadmapPage />)} />
              <Route path="studio" element={s(<StudioLauncher />)} />
              <Route path="studio/:conceptId" element={s(<StudioPage />)} />
              <Route path="activity" element={s(<ActivityPage />)} />
              <Route path="assessment" element={s(<AssessmentPage />)} />
              <Route path="viva/:id" element={s(<VivaPage />)} />
              <Route path="skills" element={s(<ProfilePage />)} />
              <Route path="college" element={s(<CollegePage />)} />
              <Route path="college/students/:id" element={s(<StudentDetailPage />)} />
              <Route path="manager/academic" element={s(<AcademicPage />)} />
              <Route path="manager/associates" element={s(<AssociatesPage />)} />
              <Route path="manager/projects" element={s(<ProjectsPage />)} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </BrowserRouter>
        </Splash>
      </ToastProvider>
    </AuthProvider>
  </StrictMode>,
);
