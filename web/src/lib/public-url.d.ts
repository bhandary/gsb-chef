export function publicUrl(
  requestUrl: string,
  headers: { get(name: string): string | null },
): URL;
