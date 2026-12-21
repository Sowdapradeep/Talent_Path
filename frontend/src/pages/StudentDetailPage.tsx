import { useParams } from "react-router-dom";
import { PageHeader, pageBody } from "@/components/Layout";
import { LoadState } from "@/components/ui/primitives";
import { useApi } from "@/lib/auth";
import type { LearnerDetail } from "@/types/monitoring";
import { SkillProfileView } from "./ProfilePage";

export default function StudentDetailPage() {
  const { id } = useParams();
  const data = useApi<LearnerDetail>(`/api/college/students/${id}`, [id]);
  const s = data.data?.summary;
  return (
    <div>
      <PageHeader title={s?.name ?? "Student"} subtitle={s ? `${s.department ?? ""} · goal: ${s.career_goal ?? "none set"}` : undefined}
        back="/college" />
      <div className={pageBody}>
        <LoadState state={data}>{(d) => <SkillProfileView profile={d.profile} analytics={d.analytics} />}</LoadState>
      </div>
    </div>
  );
}
