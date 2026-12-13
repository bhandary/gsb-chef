export function isLocalHttpHost(hostname) {
  const host = String(hostname || "").toLowerCase();
  return (
    host === "localhost" ||
    host === "127.0.0.1" ||
    host === "[::1]" ||
    host === "::1"
  );
}

export function cookieSecure(requestUrl, appBaseUrl) {
  for (const value of [requestUrl, appBaseUrl]) {
    if (!value) continue;
    try {
      const url = new URL(value);
      if (url.protocol === "http:" && isLocalHttpHost(url.hostname)) {
        return false;
      }
    } catch {
      continue;
    }
  }
  return true;
}
