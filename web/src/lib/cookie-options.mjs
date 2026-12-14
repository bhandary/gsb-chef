export function isLocalHttpHost(hostname) {
  const host = String(hostname || "").toLowerCase();
  return (
    host === "localhost" ||
    host === "127.0.0.1" ||
    host === "[::1]" ||
    host === "::1"
  );
}

export function cookieSecure(requestUrl) {
  if (!requestUrl) return true;
  try {
    const url = new URL(requestUrl);
    if (url.protocol === "http:" && isLocalHttpHost(url.hostname)) {
      return false;
    }
  } catch {
    return true;
  }
  return true;
}
