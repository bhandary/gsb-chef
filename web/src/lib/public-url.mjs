const HOST_RE = /^[a-z0-9.-]+(:\d{1,5})?$|^\[[0-9a-f:]+\](:\d{1,5})?$/i;

function firstHeaderValue(headers, name) {
  const raw = headers?.get?.(name);
  if (raw == null || raw === "") return "";
  return String(raw).split(",")[0].trim();
}

/**
 * Rebuild the browser-facing URL when Next.js `request.url` reflects the
 * process bind address (e.g. https://localhost:3000 behind a reverse proxy).
 */
export function publicUrl(requestUrl, headers) {
  const fallback = new URL(requestUrl);
  const host =
    firstHeaderValue(headers, "x-forwarded-host") ||
    firstHeaderValue(headers, "host");
  if (!host || !HOST_RE.test(host)) {
    return fallback;
  }
  const forwardedProto = firstHeaderValue(
    headers,
    "x-forwarded-proto",
  ).toLowerCase();
  const protocol =
    forwardedProto === "http" || forwardedProto === "https"
      ? `${forwardedProto}:`
      : fallback.protocol;
  return new URL(
    `${protocol}//${host}${fallback.pathname}${fallback.search}${fallback.hash}`,
  );
}
