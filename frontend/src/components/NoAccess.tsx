import { Link } from "react-router-dom";
import { Lock } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Empty } from "@/components/ui/primitives";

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
