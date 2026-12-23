import { describe, expect, it } from "vitest";
import { clampCrop, cropRect } from "./avatar";

describe("profile picture crop", () => {
  it("starts as the centred square that fills the frame", () => {
    expect(cropRect(400, 200, { zoom: 1, x: 0, y: 0 })).toEqual({ sx: 100, sy: 0, side: 200 });
  });
  it("zooming in shows a smaller square around the same centre", () => {
    expect(cropRect(400, 400, { zoom: 2, x: 0, y: 0 })).toEqual({ sx: 100, sy: 100, side: 200 });
  });
  it("moving the picture right shows more of its left side", () => {
    const r = cropRect(400, 400, { zoom: 2, x: 0.25, y: 0 });
    expect(r.sx).toBe(50);
  });
  it("never leaves an empty edge in the frame and keeps the zoom in range", () => {
    expect(clampCrop(400, 200, { zoom: 1, x: 5, y: 5 })).toEqual({ zoom: 1, x: 0.5, y: 0 });
    expect(clampCrop(200, 200, { zoom: 9, x: 0, y: 0 }).zoom).toBe(4);
    expect(clampCrop(200, 200, { zoom: 0.2, x: 1, y: 0 })).toEqual({ zoom: 1, x: 0, y: 0 });
    const r = cropRect(400, 200, { zoom: 1, x: -5, y: 0 });
    expect(r.sx + r.side).toBeLessThanOrEqual(400);
    expect(r.sx).toBeGreaterThanOrEqual(0);
  });
});
