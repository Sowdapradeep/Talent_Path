import { Component, lazy, StrictMode, Suspense, type ReactNode } from "react";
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
const InvitePage = lazy(() => import("@/pages/access/InvitePage"));
const ForgotPage = lazy(() => import("@/pages/access/ForgotPage"));
const ResetPage = lazy(() => import("@/pages/access/ResetPage"));
const PrivacyPage = lazy(() => import("@/pages/access/PrivacyPage"));
const PeoplePage = lazy(() => import("@/pages/access/PeoplePage"));
const PersonPage = lazy(() => import("@/pages/access/PersonPage"));
const QueriesPage = lazy(() => import("@/pages/access/QueriesPage"));
const QueryDetailPage = lazy(() => import("@/pages/access/QueriesPage").then((m) => ({ default: m.QueryDetailPage })));

// Screens other than sign-in and the dashboard load on first visit, so the Monaco editor
// and most of the chart code are not in the first download.
const StartLearningPage = lazy(() => import("@/pages/StartLearningPage"));
const DiagnosticPage = lazy(() => import("@/pages/DiagnosticPage"));
const CheckPage = lazy(() => import("@/pages/CheckPage"));
const RoadmapPage = lazy(() => import("@/pages/RoadmapPage"));
const StudioPage = lazy(() => import("@/features/studio/StudioPage"));
const StudioLauncher = lazy(() => import("@/features/studio/StudioLauncher"));
const ActivityPage = lazy(() => import("@/pages/ActivityPage"));
const AssessmentPage = lazy(() => import("@/pages/AssessmentPage"));
const VivaPage = lazy(() => import("@/features/viva/VivaPage"));
const ProfilePage = lazy(() => import("@/pages/ProfilePage"));
const CollegePage = lazy(() => import("@/pages/CollegePage"));
const StudentDetailPage = lazy(() => import("@/pages/StudentDetailPage"));
const AcademicPage = lazy(() => import("@/pages/manager/AcademicPage"));
const AssociatesPage = lazy(() => import("@/pages/manager/AssociatesPage"));
const ProjectsPage = lazy(() => import("@/pages/manager/ProjectsPage"));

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

/** Administrators manage access and do not learn here, so their home is People & access. */
function Home() {
  const { user } = useAuth();
  return user?.role === "admin" ? <Navigate to="/people" replace /> : <DashboardPage />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <ToastProvider>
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
              <Route path="queries" element={s(<QueriesPage />)} />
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
              <Route path="profile" element={s(<ProfilePage />)} />
              <Route path="college" element={s(<CollegePage />)} />
              <Route path="college/students/:id" element={s(<StudentDetailPage />)} />
              <Route path="manager/academic" element={s(<AcademicPage />)} />
              <Route path="manager/associates" element={s(<AssociatesPage />)} />
              <Route path="manager/projects" element={s(<ProjectsPage />)} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  </StrictMode>,
);
