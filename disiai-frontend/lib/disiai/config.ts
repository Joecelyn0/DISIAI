export const DISIAI_BACKEND_URL =
  process.env.DISIAI_BACKEND_URL ?? "http://127.0.0.1:8000";

export function disiaiUrl(path: string): string {
  return `${DISIAI_BACKEND_URL.replace(/\/$/, "")}${path}`;
}
