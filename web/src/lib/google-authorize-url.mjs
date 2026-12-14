export function googleAuthorizeUrl(value) {
  if (typeof value !== "string" || !value) return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:") return null;
    if (url.hostname !== "accounts.google.com") return null;
    return url.toString();
  } catch {
    return null;
  }
}
