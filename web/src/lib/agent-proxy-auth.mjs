const SESSION_COOKIE = "gsb_session";
const FORWARDED_HEADERS = [
  "content-type",
  "accept",
  "content-length",
  "last-event-id",
  "x-auth-scheme",
  "prefer",
];

export function headersForLangGraph(requestHeaders, sessionToken) {
  const out = {};
  const get =
    requestHeaders && typeof requestHeaders.get === "function"
      ? (name) => requestHeaders.get(name)
      : (name) => (requestHeaders ? requestHeaders[name] : null);
  for (const name of FORWARDED_HEADERS) {
    const value = get(name);
    if (value) out[name] = value;
  }
  out["x-gsb-session"] = sessionToken;
  return out;
}

function readCookie(header, name) {
  if (!header) return "";
  for (const part of header.split(";")) {
    const separator = part.indexOf("=");
    if (separator === -1) continue;
    const key = part.slice(0, separator).trim();
    if (key !== name) continue;
    const raw = part.slice(separator + 1).trim();
    try {
      return decodeURIComponent(raw);
    } catch {
      return raw;
    }
  }
  return "";
}

export function readSessionToken(cookieHeader) {
  return readCookie(cookieHeader, SESSION_COOKIE);
}

export async function authorizeAgentProxy({
  cookieHeader,
  authApiUrl,
  fetchImpl,
}) {
  const token = readSessionToken(cookieHeader);
  if (!token) {
    return { ok: false, status: 401, body: { error: "Sign in required." } };
  }
  let response;
  try {
    response = await fetchImpl(`${authApiUrl}/auth/me`, {
      headers: { authorization: `Bearer ${token}` },
    });
  } catch {
    return { ok: false, status: 401, body: { error: "Sign in required." } };
  }
  if (!response.ok) {
    return { ok: false, status: 401, body: { error: "Sign in required." } };
  }
  return { ok: true, sessionToken: token };
}
