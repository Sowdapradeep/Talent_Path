/** Administrator panel on a learner's profile: grant a skill level by hand with a reason, or revoke a grant.
 *  A grant is shown as "Granted by administrator" with its reason, never as "Verified", and candidate ranking ignores it. */
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorNote, Field, Input, Select } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api, levelName } from "@/lib/api";
import { useApi } from "@/lib/auth";
import type { Catalog } from "@/types/catalog";
import type { SkillGrant } from "@/types/profile";

export function GrantSkill({ personId, granted, saved }: { personId: number; granted: SkillGrant[]; saved: () => void }) {
  const catalog = useApi<Catalog>("/api/catalog");
  const [tech, setTech] = useState("");
  const [level, setLevel] = useState("3");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const toast = useToast();
  const trimmed = reason.trim();
  const reasonError = reason && trimmed.length < 3 ? "Give a reason of at least 3 characters" : null;
  const ready = tech && trimmed.length >= 3 && trimmed.length <= 300;

  const grant = async () => {
    setBusy(true); setError(null);
    try {
      await api(`/api/people/${personId}/grants`, { method: "POST", json: { technology_id: tech, level: Number(level), reason: trimmed } });
      toast.success("Skill granted");
      setTech(""); setReason(""); saved();
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const revoke = async (id: number) => {
    if (!confirm("Revoke this granted skill?")) return;
    setError(null);
    try { await api(`/api/people/${personId}/grants/${id}`, { method: "DELETE" }); toast.success("Grant revoked"); saved(); }
    catch (e) { setError(e); }
  };

  return (
    <Card data-testid="grant-skill">
      <CardHeader title="Grant a skill (administrator)"
        subtitle="For a skill proven outside TalentPath, such as a certification. It shows as Granted with your reason, never as Verified, and candidate ranking does not count it." />
      <CardBody className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_10rem]">
          <Field label="Technology">{(id) => (
            <Select id={id} value={tech} onChange={(e) => setTech(e.target.value)}>
              <option value="">Choose a technology</option>
              {(catalog.data?.technologies ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </Select>
          )}</Field>
          <Field label="Level">{(id) => (
            <Select id={id} value={level} onChange={(e) => setLevel(e.target.value)}>
              {[1, 2, 3, 4].map((l) => <option key={l} value={l}>L{l} · {levelName[l]}</option>)}
            </Select>
          )}</Field>
        </div>
        <Field label="Reason" hint="Shown on the badge, for example: AWS Certified Developer, checked 20 Dec 2026" error={reasonError}>{(id) => (
          <Input id={id} value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} aria-invalid={!!reasonError} />
        )}</Field>
        <Button size="sm" loading={busy} disabled={!ready} onClick={grant}>Grant skill</Button>
        <ErrorNote error={error} />
        {granted.length > 0 && (
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 text-sm">
            {granted.map((g) => (
              <li key={g.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                <span><b>{g.technology}</b> · L{g.level} · <span className="text-slate-500">{g.reason}</span></span>
                <Button size="sm" variant="outline" onClick={() => revoke(g.id)}>Revoke</Button>
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}
