const MAX_BYTES = 5 * 1024 * 1024;

export function certificateFileError(file: File | null): string | null {
  if (!file) return "Choose a certificate file";
  if (!/\.(pdf|jpe?g|png)$/i.test(file.name)) return "Use a PDF, JPG or PNG file";
  if (file.size === 0) return "This file is empty";
  if (file.size > MAX_BYTES) return "Choose a file up to 5 MB";
  return null;
}
