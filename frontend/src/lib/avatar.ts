/** Turns a chosen picture into a small square image for the profile (the server accepts at most 512 KB). */
export const AVATAR_TYPES = ["image/png", "image/jpeg", "image/webp"];
export const AVATAR_INPUT_MAX = 2 * 1024 * 1024; // what may be chosen; it is shrunk before upload
export const AVATAR_MAX = 512 * 1024;
const SIDE = 256;

export function avatarFileError(file: File): string | null {
  if (!AVATAR_TYPES.includes(file.type)) return "Choose a PNG, JPEG or WebP image";
  if (file.size === 0) return "This file is empty";
  if (file.size > AVATAR_INPUT_MAX) return "Choose an image of at most 2 MB";
  return null;
}

/** Where the picture sits in the round frame: zoom 1 fills the frame, x and y move the picture's centre away from
 * the frame's centre, as a share of the frame's width (so the same crop works at any on-screen size). */
export type AvatarCrop = { zoom: number; x: number; y: number };
export const CROP_START: AvatarCrop = { zoom: 1, x: 0, y: 0 };
export const ZOOM_MIN = 1, ZOOM_MAX = 4;

/** Keeps the zoom in range and the picture covering the whole frame (no empty edge can be dragged in). */
export function clampCrop(w: number, h: number, c: AvatarCrop): AvatarCrop {
  const zoom = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, c.zoom));
  const base = 1 / Math.min(w, h);                   // frame widths per image pixel at zoom 1
  const maxX = (w * base * zoom - 1) / 2, maxY = (h * base * zoom - 1) / 2;
  return { zoom, x: Math.min(maxX, Math.max(-maxX, c.x)), y: Math.min(maxY, Math.max(-maxY, c.y)) };
}

/** The square of the picture (in image pixels) that the frame shows. */
export function cropRect(w: number, h: number, crop: AvatarCrop): { sx: number; sy: number; side: number } {
  const c = clampCrop(w, h, crop);
  const side = Math.min(w, h) / c.zoom;              // the frame's width in image pixels
  return { sx: w / 2 - side / 2 - c.x * side, sy: h / 2 - side / 2 - c.y * side, side };
}

/** Reads a chosen file as an image. Rejects files that are not readable pictures. The caller revokes img.src. */
export async function loadAvatar(file: File): Promise<HTMLImageElement> {
  const err = avatarFileError(file);
  if (err) throw new Error(err);
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const i = new Image();
      i.onload = () => resolve(i);
      i.onerror = () => reject(new Error("This picture could not be read. Choose another image."));
      i.src = url;
    });
    if (!img.naturalWidth || !img.naturalHeight) throw new Error("This picture could not be read. Choose another image.");
    return img;
  } catch (e) {
    URL.revokeObjectURL(url);
    throw e;
  }
}

/** The part of the picture inside the frame, as a 256×256 image ready to upload. */
export function cropAvatar(img: HTMLImageElement, crop: AvatarCrop): string {
  const { sx, sy, side } = cropRect(img.naturalWidth, img.naturalHeight, crop);
  const canvas = document.createElement("canvas");
  canvas.width = SIDE; canvas.height = SIDE;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("This browser cannot prepare the picture");
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, sx, sy, side, side, 0, 0, SIDE, SIDE);
  let out = canvas.toDataURL("image/webp", 0.85);
  if (!out.startsWith("data:image/webp")) out = canvas.toDataURL("image/jpeg", 0.85); // browsers without WebP output
  if ((out.length - out.indexOf(",") - 1) * 3 / 4 > AVATAR_MAX) throw new Error("The picture is too large even after shrinking");
  return out;
}
