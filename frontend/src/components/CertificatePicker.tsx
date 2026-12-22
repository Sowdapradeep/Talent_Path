import { useState } from "react";
import { FileCheck2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ErrorNote, Field, Input } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { certificateText } from "@/lib/validate";

export type CertificateRef = { id: number; name: string };
type Doc = { id: number; name: string; kind: string };

const MAX_BYTES = 5 * 1024 * 1024;
const today = () => new Date().toISOString().slice(0, 10);

export function certificateFileError(file: File | null): string | null {
  if (!file) return "Choose a certificate file";
  if (!/\.(pdf|jpe?g|png)$/i.test(file.name)) return "Use a PDF, JPG or PNG file";
  if (file.size === 0) return "This file is empty";
  if (file.size > MAX_BYTES) return "Choose a file up to 5 MB";
  return null;
}

/**
 * Attach a certificate to a skill claimed from a certificate: pick one already uploaded to the
 * profile, or upload a new one (which is also added to the profile's Credentials).
 */
export function CertificatePicker({ skill, value, onChange }: {
  skill: string;
  value: CertificateRef | null | undefined;
  onChange: (c: CertificateRef) => void;
}) {
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <div className="flex flex-wrap items-center gap-2 text-xs" data-testid="certificate-summary">
        {value
          ? <span className="inline-flex items-center gap-1 text-slate-700 dark:text-slate-200"><FileCheck2 size={14} className="text-emerald-600" />Certificate: <b className="font-medium">{value.name}</b></span>
          : <span className="text-amber-700 dark:text-amber-400">No certificate attached yet</span>}
        <Button variant="outline" size="sm" className="h-7 px-2 text-xs" data-testid="certificate-choose"
                aria-label={`${value ? "Change" : "Choose"} certificate for ${skill}`} onClick={() => setOpen(true)}>
          {value ? "Change" : "Choose certificate"}
        </Button>
      </div>
    );
  }
  return <Panel skill={skill} value={value} onClose={() => setOpen(false)} onPick={(c) => { onChange(c); setOpen(false); }} />;
}

function Panel({ skill, value, onClose, onPick }: {
  skill: string; value: CertificateRef | null | undefined; onClose: () => void; onPick: (c: CertificateRef) => void;
}) {
  const docs = useApi<Doc[]>("/api/passport/documents");
  const certs = (docs.data ?? []).filter((d) => d.kind === "Certificate");
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [issuer, setIssuer] = useState("");
  const [issued, setIssued] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [tried, setTried] = useState(false);

  const fileErr = certificateFileError(file);
  const titleErr = certificateText(title, "The certificate name");
  const issuerErr = certificateText(issuer, "Who issued it");
  const dateErr = !issued ? "Enter the issue date" : issued > today() ? "The issue date can't be in the future" : null;

  const upload = async () => {
    setTried(true);
    if (fileErr || titleErr || issuerErr || dateErr || !file) return;
    setBusy(true);
    setError(null);
    try {
      const body = new FormData();
      body.append("file", file);
      body.append("certificate", title.trim());
      body.append("issuer", issuer.trim());
      body.append("issue_date", issued);
      const saved = await api<CertificateRef>("/api/passport/certificates", { method: "POST", body });
      onPick({ id: saved.id, name: saved.name });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-900/40" data-testid="certificate-panel">
      <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">Certificate for {skill}</div>
      <section aria-label="Your uploaded certificates">
        <div className="mb-1 text-xs text-slate-500">Already in your profile</div>
        {docs.loading ? <div className="text-xs text-slate-500">Loading…</div>
          : docs.error ? <ErrorNote error={docs.error} onRetry={() => void docs.reload()} />
          : certs.length === 0 ? <div className="text-xs text-slate-500" data-testid="certificate-none">You haven't uploaded any certificates yet.</div>
          : (
            <ul className="space-y-1">
              {certs.map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-2 rounded-md bg-white px-2 py-1 text-xs dark:bg-slate-800">
                  <span className="truncate" title={d.name}>{d.name}</span>
                  <Button size="sm" variant={value?.id === d.id ? "default" : "outline"} className="h-7 px-2 text-xs"
                          data-testid="certificate-use" onClick={() => onPick({ id: d.id, name: d.name })}>
                    {value?.id === d.id ? "Selected" : "Use this"}
                  </Button>
                </li>
              ))}
            </ul>
          )}
      </section>
      <section aria-label="Upload a new certificate" className="space-y-2 border-t border-slate-200 pt-3 dark:border-slate-700">
        <div className="text-xs text-slate-500">Or upload a new one. It's added to your profile's Credentials.</div>
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label="Certificate file (PDF, JPG or PNG, up to 5 MB)" error={tried ? fileErr : null}>
            {(id) => <Input id={id} type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" data-testid="certificate-file"
                   onChange={(e) => setFile(e.target.files?.[0] ?? null)} />}
          </Field>
          <Field label="Certificate name" error={tried ? titleErr : null}>
            {(id) => <Input id={id} value={title} maxLength={80} data-testid="certificate-name" onChange={(e) => setTitle(e.target.value)} placeholder="e.g. AWS Cloud Practitioner" />}
          </Field>
          <Field label="Issued by" error={tried ? issuerErr : null}>
            {(id) => <Input id={id} value={issuer} maxLength={80} data-testid="certificate-issuer" onChange={(e) => setIssuer(e.target.value)} placeholder="e.g. Amazon Web Services" />}
          </Field>
          <Field label="Issue date" error={tried ? dateErr : null}>
            {(id) => <Input id={id} type="date" value={issued} max={today()} data-testid="certificate-date" onChange={(e) => setIssued(e.target.value)} />}
          </Field>
        </div>
        {error ? <ErrorNote error={error} /> : null}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" loading={busy} data-testid="certificate-upload" onClick={() => void upload()}><Upload size={14} />Upload and use</Button>
          <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
      </section>
    </div>
  );
}
