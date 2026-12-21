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

/** Centre-crops to a square and scales to 256×256. Rejects files that are not readable images. */
export async function shrinkAvatar(file: File): Promise<string> {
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
    const side = Math.min(img.naturalWidth, img.naturalHeight);
    const canvas = document.createElement("canvas");
    canvas.width = SIDE; canvas.height = SIDE;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("This browser cannot prepare the picture");
    ctx.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side, 0, 0, SIDE, SIDE);
    let out = canvas.toDataURL("image/webp", 0.85);
    if (!out.startsWith("data:image/webp")) out = canvas.toDataURL("image/jpeg", 0.85); // browsers without WebP output
    if ((out.length - out.indexOf(",") - 1) * 3 / 4 > AVATAR_MAX) throw new Error("The picture is too large even after shrinking");
    return out;
  } finally {
    URL.revokeObjectURL(url);
  }
}
