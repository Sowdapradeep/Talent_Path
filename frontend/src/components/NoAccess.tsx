import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Lock } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Empty } from "@/components/ui/primitives";
import { useAuth } from "@/lib/auth";

/** Shown when someone opens, by its address, a screen their role doesn't have. */
export function NoAccess({ title = "No access" }: { title?: string }) {
  return (
    <>
      <PageHeader title={title} />
      <div className={pageBody} data-testid="no-access">
        <Empty icon={<Lock size={22} />} action={<Link to="/" className="text-sm font-medium text-brand-700 hover:underline">Go to Overview</Link>}>
          You don't have access to this page. If you think you should, ask your mentor or administrator.
        </Empty>
      </div>
    </>
  );
}

/** Shows the screen only to the given roles; everyone else gets the plain "no access" message instead of a
 * half-working page with a server error. The server refuses these actions anyway. */
/** The Testing page: for testers, also while they view as a test account. */
export function TesterGate({ children }: { children: ReactNode }) {
  const { user, testerMode } = useAuth();
  if (!user || !(testerMode || user.role === "tester")) return <NoAccess title="Testing" />;
  return <>{children}</>;
}

export function RoleGate({ roles, title, children }: { roles: string[]; title: string; children: ReactNode }) {
  const { user } = useAuth();
  if (!user || !roles.includes(user.role)) return <NoAccess title={title} />;
  return <>{children}</>;
}
