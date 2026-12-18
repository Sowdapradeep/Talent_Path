import { Fragment, type ReactNode } from "react";

/**
 * Small, safe Markdown renderer for tutor replies: fenced code blocks, inline code, bold,
 * bullet and numbered lists, simple tables and paragraphs. Builds React elements (no raw HTML).
 */
export function Markdown({ text }: { text: string }) {
  const parts = text.split(/```(\w*)\n?([\s\S]*?)```/g);
  const out: ReactNode[] = [];
  for (let i = 0; i < parts.length; i += 3) {
    out.push(<Blocks key={`t${i}`} text={parts[i] ?? ""} />);
    if (i + 2 < parts.length) {
      const lang = parts[i + 1];
      out.push(
        <pre key={`c${i}`} tabIndex={0} className="my-2 overflow-x-auto rounded-md bg-[#0f172a] p-3 text-xs leading-relaxed text-[#e2e8f0]" data-lang={lang || undefined}>
          <code>{(parts[i + 2] ?? "").replace(/\n$/, "")}</code>
        </pre>,
      );
    }
  }
  return <div className="space-y-2">{out}</div>;
}

function Blocks({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);
  return (
    <>
      {blocks.map((b, i) => {
        const lines = b.split("\n");
        if (lines.every((l) => /^\s*[-*]\s+/.test(l))) {
          return <ul key={i} className="list-disc space-y-0.5 pl-5">{lines.map((l, j) => <li key={j}>{inline(l.replace(/^\s*[-*]\s+/, ""))}</li>)}</ul>;
        }
        if (lines.every((l) => /^\s*\d+[.)]\s+/.test(l))) {
          return <ol key={i} className="list-decimal space-y-0.5 pl-5">{lines.map((l, j) => <li key={j}>{inline(l.replace(/^\s*\d+[.)]\s+/, ""))}</li>)}</ol>;
        }
        if (lines.length >= 2 && lines.every((l) => l.trim().startsWith("|")) && /^\|?\s*:?-{2,}/.test(lines[1]!.trim())) {
          const row = (l: string) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
          return (
            <div key={i} className="overflow-x-auto">
              <table className="text-xs">
                <thead><tr>{row(lines[0]!).map((c, j) => <th key={j} className="border-b border-slate-300 px-2 py-1 text-left">{inline(c)}</th>)}</tr></thead>
                <tbody>{lines.slice(2).map((l, r) => <tr key={r}>{row(l).map((c, j) => <td key={j} className="border-b border-slate-200 px-2 py-1">{inline(c)}</td>)}</tr>)}</tbody>
              </table>
            </div>
          );
        }
        const heading = /^#{1,4}\s+(.*)$/.exec(b);
        if (heading && lines.length === 1) return <div key={i} className="font-semibold">{inline(heading[1]!)}</div>;
        return <p key={i} className="whitespace-pre-wrap">{inline(b)}</p>;
      })}
    </>
  );
}

function inline(s: string): ReactNode {
  return s.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).map((t, i) => {
    if (t.startsWith("`") && t.endsWith("`") && t.length > 2) return <code key={i} className="rounded bg-slate-200/70 px-1 py-0.5 text-[0.85em]">{t.slice(1, -1)}</code>;
    if (t.startsWith("**") && t.endsWith("**") && t.length > 4) return <strong key={i}>{t.slice(2, -2)}</strong>;
    return <Fragment key={i}>{t}</Fragment>;
  });
}
