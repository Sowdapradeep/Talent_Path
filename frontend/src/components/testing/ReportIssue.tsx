import { useCallback, useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { useLocation } from "react-router-dom";
import { Bug, Camera, Eraser, MoveUpRight, Pencil, Square, Trash2, Undo2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";
import * as v from "@/lib/validate";

type Tool = "box" | "arrow" | "pen";
type Shape = { tool: Tool; points: [number, number][] };
const COLOR = "#e11d48";
const MAX_BYTES = 2.5 * 1024 * 1024; // the base64 copy must stay under the hosting request limit (about 4.5 MB)

/** Elements marked data-report-ui are left out of the screenshot (this button and the report window). */
async function takeScreenshot(): Promise<string> {
  const { domToJpeg } = await import("modern-screenshot");
  return domToJpeg(document.body, {
    width: window.innerWidth,
    height: window.innerHeight,
    quality: 0.85,
    scale: Math.min(window.devicePixelRatio || 1, 2),
    backgroundColor: getComputedStyle(document.body).backgroundColor || "#ffffff",
    filter: (node) => !(node instanceof HTMLElement && node.dataset.reportUi !== undefined),
    // the copy keeps attributes, not live values: copy what is chosen or typed into drop-downs and fields
    onCloneNode: (cloned) => {
      if (!(cloned instanceof Element)) return;
      const live = document.body.querySelectorAll("select, input, textarea");
      const copies = cloned.querySelectorAll("select, input, textarea");
      if (live.length !== copies.length) return;
      copies.forEach((c, i) => {
        const o = live[i];
        if (o instanceof HTMLSelectElement && c instanceof HTMLSelectElement) {
          Array.from(c.options).forEach((opt, k) => (k === o.selectedIndex ? opt.setAttribute("selected", "") : opt.removeAttribute("selected")));
        } else if (o instanceof HTMLTextAreaElement) {
          c.textContent = o.value;
        } else if (o instanceof HTMLInputElement && o.type !== "password") {
          if (o.type === "checkbox" || o.type === "radio") {
            if (o.checked) c.setAttribute("checked", ""); else c.removeAttribute("checked");
          } else c.setAttribute("value", o.value);
        }
      });
    },
  });
}

function device(): string {
  const ua = navigator.userAgent;
  const browser = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "Browser";
  const os = /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Windows/.test(ua) ? "Windows" : /Mac OS/.test(ua) ? "macOS" : /Linux/.test(ua) ? "Linux" : "unknown OS";
  const theme = document.documentElement.classList.contains("dark") ? "dark" : "light";
  return `${browser} on ${os}, screen ${window.innerWidth}x${window.innerHeight}, ${theme} theme`;
}

function drawShape(ctx: CanvasRenderingContext2D, s: Shape, width: number) {
  const [a, b] = [s.points[0], s.points[s.points.length - 1]];
  ctx.strokeStyle = COLOR;
  ctx.fillStyle = COLOR;
  ctx.lineWidth = width;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  if (s.tool === "box") {
    ctx.strokeRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
    return;
  }
  if (s.tool === "pen") {
    s.points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.stroke();
    return;
  }
  ctx.moveTo(a[0], a[1]);
  ctx.lineTo(b[0], b[1]);
  ctx.stroke();
  const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
  const head = width * 5;
  ctx.beginPath();
  ctx.moveTo(b[0], b[1]);
  ctx.lineTo(b[0] - head * Math.cos(angle - Math.PI / 6), b[1] - head * Math.sin(angle - Math.PI / 6));
  ctx.lineTo(b[0] - head * Math.cos(angle + Math.PI / 6), b[1] - head * Math.sin(angle + Math.PI / 6));
  ctx.closePath();
  ctx.fill();
}

/** Draw boxes, arrows or free lines on the screenshot to point at the problem. */
function Markup({ image, shapes, setShapes, canvasRef }: {
  image: HTMLImageElement; shapes: Shape[]; setShapes: (s: Shape[]) => void; canvasRef: React.RefObject<HTMLCanvasElement | null>;
}) {
  const [tool, setTool] = useState<Tool>("box");
  const drawing = useRef<Shape | null>(null);
  const lineWidth = Math.max(3, Math.round(image.naturalWidth / 320));

  const redraw = useCallback((extra?: Shape | null) => {
    const c = canvasRef.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    ctx.drawImage(image, 0, 0, c.width, c.height);
    for (const s of extra ? [...shapes, extra] : shapes) drawShape(ctx, s, lineWidth);
  }, [canvasRef, image, shapes, lineWidth]);

  useEffect(() => { redraw(); }, [redraw]);

  const at = (e: ReactPointerEvent<HTMLCanvasElement>): [number, number] => {
    const r = e.currentTarget.getBoundingClientRect();
    return [((e.clientX - r.left) * e.currentTarget.width) / r.width, ((e.clientY - r.top) * e.currentTarget.height) / r.height];
  };
  const down = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    drawing.current = { tool, points: [at(e)] };
  };
  const move = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    const d = drawing.current;
    if (!d) return;
    d.points = d.tool === "pen" ? [...d.points, at(e)] : [d.points[0], at(e)];
    redraw(d);
  };
  const up = () => {
    const d = drawing.current;
    drawing.current = null;
    if (d && d.points.length > 1) setShapes([...shapes, d]);
  };

  const tools: { id: Tool; label: string; icon: typeof Square }[] = [
    { id: "box", label: "Box", icon: Square }, { id: "arrow", label: "Arrow", icon: MoveUpRight }, { id: "pen", label: "Draw", icon: Pencil },
  ];
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1" role="toolbar" aria-label="Mark up the screenshot">
        {tools.map((t) => (
          <Button key={t.id} type="button" size="sm" variant={tool === t.id ? "default" : "outline"} aria-pressed={tool === t.id}
                  onClick={() => setTool(t.id)}><t.icon size={14} aria-hidden /> {t.label}</Button>
        ))}
        <Button type="button" size="sm" variant="ghost" disabled={!shapes.length} onClick={() => setShapes(shapes.slice(0, -1))}>
          <Undo2 size={14} aria-hidden /> Undo</Button>
        <Button type="button" size="sm" variant="ghost" disabled={!shapes.length} onClick={() => setShapes([])}>
          <Eraser size={14} aria-hidden /> Clear marks</Button>
      </div>
      <canvas ref={canvasRef} width={image.naturalWidth} height={image.naturalHeight} data-testid="report-canvas"
              className="mx-auto block h-auto max-h-[45vh] w-auto max-w-full cursor-crosshair touch-none rounded-md border border-slate-200"
              onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
              aria-label="Screenshot. Drag on it to mark the problem." />
    </div>
  );
}

/** Testers only: a floating button that takes a screenshot of the current screen and opens the report window. */
export function ReportIssue() {
  const { testerMode, user } = useAuth();
  const location = useLocation();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [image, setImage] = useState<HTMLImageElement | null>(null);
  const [shotFailed, setShotFailed] = useState(false);
  const [shapes, setShapes] = useState<Shape[]>([]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState("");
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const capture = useCallback(async () => {
    setCapturing(true);
    setShotFailed(false);
    try {
      const url = await takeScreenshot();
      const img = new Image();
      await new Promise<void>((resolve, reject) => { img.onload = () => resolve(); img.onerror = () => reject(new Error("image")); img.src = url; });
      setImage(img);
      setShapes([]);
    } catch {
      setImage(null);
      setShotFailed(true);
    } finally {
      setCapturing(false);
    }
  }, []);

  const start = async () => {
    setPage(location.pathname + location.search);
    await capture(); // before the window opens, so the window is not in the picture
    setOpen(true);
  };

  const retake = async () => {
    setOpen(false);
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    await capture();
    setOpen(true);
  };

  const close = () => {
    setOpen(false);
    setImage(null);
    setShapes([]);
    setShotFailed(false);
  };

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !busy) close(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, busy]);

  const exportShot = (): string | null => {
    const c = canvasRef.current;
    if (!image || !c) return null;
    for (const q of [0.85, 0.7, 0.55]) {
      const url = c.toDataURL("image/jpeg", q);
      if ((url.length * 3) / 4 < MAX_BYTES) return url;
    }
    // still too big: a smaller copy
    const small = document.createElement("canvas");
    const k = Math.sqrt(MAX_BYTES / ((c.toDataURL("image/jpeg", 0.55).length * 3) / 4));
    small.width = Math.round(c.width * k);
    small.height = Math.round(c.height * k);
    small.getContext("2d")?.drawImage(c, 0, 0, small.width, small.height);
    return small.toDataURL("image/jpeg", 0.7);
  };

  const titleErr = v.shown(title, v.required(title, 3, "This"));
  const descErr = v.shown(description, v.required(description, 3, "This"));

  const send = async () => {
    if (titleErr || descErr) return;
    setBusy(true);
    try {
      await api("/api/testing/reports", { method: "POST", json: {
        title: title.trim(), description: description.trim(), page, device: device(), screenshot: exportShot() } });
      toast.success("Thanks! Your report is in Help & queries.");
      setTitle("");
      setDescription("");
      close();
    } catch (e) {
      toast.error(e);
    } finally {
      setBusy(false);
    }
  };

  if (!testerMode || !user) return null;
  return (
    <>
      {!open && (
        <button type="button" data-report-ui onClick={() => void start()} disabled={capturing} data-testid="report-issue"
                className="fixed bottom-4 right-4 z-[60] flex items-center gap-2 rounded-full bg-rose-600 px-4 py-3 text-sm font-semibold text-white shadow-lg transition hover:bg-rose-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-600 disabled:opacity-80">
          {capturing ? <Camera size={18} className="animate-pulse" aria-hidden /> : <Bug size={18} aria-hidden />}
          <span>{capturing ? "Taking screenshot…" : "Report issue"}</span>
        </button>
      )}
      {open && (
        <div data-report-ui className="tp-overlay fixed inset-0 z-[70] flex items-end justify-center bg-slate-900/50 p-0 backdrop-blur-sm sm:items-center sm:p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="report-title"
               className="flex max-h-[100dvh] w-full max-w-3xl flex-col overflow-hidden rounded-t-xl bg-surface shadow-2xl sm:max-h-[92vh] sm:rounded-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 id="report-title" className="flex items-center gap-2 text-base font-semibold"><Bug size={18} className="text-rose-600" aria-hidden /> Report an issue</h2>
              <button type="button" onClick={close} disabled={busy} aria-label="Close" className="rounded p-1 text-slate-500 hover:bg-slate-100"><X size={18} /></button>
            </div>
            <form className="flex-1 space-y-4 overflow-y-auto p-4" onSubmit={(e) => { e.preventDefault(); void send(); }}>
              {image ? (
                <Markup image={image} shapes={shapes} setShapes={setShapes} canvasRef={canvasRef} />
              ) : (
                <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                  {shotFailed ? "The screenshot couldn't be taken on this screen. Describe what you see, or try again." : "No screenshot will be sent."}
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="outline" onClick={() => void retake()} disabled={capturing || busy}>
                  <Camera size={14} aria-hidden /> {image ? "Retake screenshot" : "Take screenshot"}</Button>
                {image && <Button type="button" size="sm" variant="ghost" onClick={() => { setImage(null); setShapes([]); }} disabled={busy}>
                  <Trash2 size={14} aria-hidden /> Remove screenshot</Button>}
              </div>
              <Field label="What's wrong, in a few words" error={titleErr}>{(id) => (
                <Input id={id} required minLength={3} maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)}
                       placeholder="For example: Run button does nothing" data-testid="report-title" autoFocus />
              )}</Field>
              <Field label="What happened" hint="What you did, what you expected, and what happened instead." error={descErr}>{(id) => (
                <Textarea id={id} required minLength={3} maxLength={5000} rows={4} value={description} onChange={(e) => setDescription(e.target.value)}
                          data-testid="report-description" />
              )}</Field>
              <p className="text-xs text-slate-500">Sent with the report: this page ({page}), the view you're using
                ({user.role === "tester" ? "Tester" : user.role}) and your browser and screen size.</p>
              <div className={cn("flex flex-wrap justify-end gap-2")}>
                <Button type="button" variant="ghost" onClick={close} disabled={busy}>Cancel</Button>
                <Button loading={busy} disabled={Boolean(titleErr || descErr)} data-testid="report-send">Send report</Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
