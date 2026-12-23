import { useRef } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";
import { type AvatarCrop, CROP_START, ZOOM_MAX, ZOOM_MIN, clampCrop } from "@/lib/avatar";

const FRAME = 224; // on-screen frame, px

/** Position a picture in the round profile frame before saving: drag it (mouse, touch or pen), zoom with the slider
 *  or the mouse wheel, or use the arrow keys and + / − on the frame. What is inside the circle is what gets saved. */
export function AvatarCropper({ img, crop, onChange }: { img: HTMLImageElement; crop: AvatarCrop; onChange: (c: AvatarCrop) => void }) {
  const w = img.naturalWidth, h = img.naturalHeight;
  const drag = useRef<{ id: number; px: number; py: number; start: AvatarCrop } | null>(null);
  const set = (c: AvatarCrop) => onChange(clampCrop(w, h, c));

  const scale = (FRAME / Math.min(w, h)) * crop.zoom; // on-screen px per image px
  const zoomBy = (d: number) => set({ ...crop, zoom: Math.round((crop.zoom + d) * 100) / 100 });

  const onKey = (e: React.KeyboardEvent) => {
    const step = e.shiftKey ? 0.1 : 0.02;
    const moves: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (moves[e.key]) { e.preventDefault(); set({ ...crop, x: crop.x + moves[e.key]![0], y: crop.y + moves[e.key]![1] }); }
    else if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomBy(0.1); }
    else if (e.key === "-") { e.preventDefault(); zoomBy(-0.1); }
  };

  return (
    <div className="space-y-3" data-testid="avatar-cropper">
      <div
        role="application"
        aria-label="Picture position. Drag to move, use the arrow keys to move and plus or minus to zoom."
        tabIndex={0}
        className="relative mx-auto cursor-grab touch-none select-none active:cursor-grabbing overflow-hidden rounded-xl bg-slate-100 outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
        style={{ width: FRAME, height: FRAME }}
        onPointerDown={(e) => {
          try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* capture refused (Safari, a stale pointer): the drag still works inside the frame */ }
          drag.current = { id: e.pointerId, px: e.clientX, py: e.clientY, start: crop };
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (!d || d.id !== e.pointerId) return;
          set({ ...d.start, x: d.start.x + (e.clientX - d.px) / FRAME, y: d.start.y + (e.clientY - d.py) / FRAME });
        }}
        onPointerUp={() => { drag.current = null; }}
        onPointerCancel={() => { drag.current = null; }}
        onWheel={(e) => zoomBy(e.deltaY < 0 ? 0.1 : -0.1)}
        onKeyDown={onKey}
        data-testid="avatar-crop-frame"
      >
        <img
          src={img.src} alt="" aria-hidden draggable={false}
          className="pointer-events-none absolute left-1/2 top-1/2 max-w-none"
          style={{ width: w * scale, height: h * scale,
                   transform: `translate(-50%, -50%) translate(${crop.x * FRAME}px, ${crop.y * FRAME}px)` }}
        />
        {/* everything outside the circle is dimmed: that part is not saved */}
        <div aria-hidden className="pointer-events-none absolute inset-0 rounded-full" style={{ boxShadow: "0 0 0 999px rgba(15, 23, 42, 0.55)" }} />
        <div aria-hidden className="pointer-events-none absolute inset-0 rounded-full ring-2 ring-white/80" />
      </div>
      <div className="mx-auto flex items-center gap-2" style={{ width: FRAME }}>
        <button type="button" aria-label="Zoom out" onClick={() => zoomBy(-0.1)} className="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-700"><Minus size={14} /></button>
        <input type="range" min={ZOOM_MIN} max={ZOOM_MAX} step={0.01} value={crop.zoom} aria-label="Zoom"
          onChange={(e) => set({ ...crop, zoom: Number(e.target.value) })} className="h-1 flex-1 accent-brand-600" data-testid="avatar-zoom" />
        <button type="button" aria-label="Zoom in" onClick={() => zoomBy(0.1)} className="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-700"><Plus size={14} /></button>
        <button type="button" aria-label="Reset position" onClick={() => set(CROP_START)} className="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-700" data-testid="avatar-crop-reset"><RotateCcw size={14} /></button>
      </div>
      <p className="text-center text-xs text-slate-500">Drag the picture to move it; zoom to fit your face in the circle.</p>
    </div>
  );
}
