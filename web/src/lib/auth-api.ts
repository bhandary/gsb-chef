import { cookieSecure } from "./cookie-options.mjs";

export const SESSION_COOKIE = "gsb_session";
export const OAUTH_BROWSER_COOKIE = "gsb_oauth";
const SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 14;
const OAUTH_BROWSER_MAX_AGE_SECONDS = 600;

export function authApiUrl(): string {
  return process.env.AUTH_API_URL || "http://127.0.0.1:8000";
}

function cookieBase(request?: { url: string }) {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    path: "/",
    secure: cookieSecure(request?.url, process.env.APP_BASE_URL),
  };
}

export function sessionCookieOptions(request?: { url: string }) {
  return {
    ...cookieBase(request),
    maxAge: SESSION_MAX_AGE_SECONDS,
  };
}

export function oauthBrowserCookieOptions(request?: { url: string }) {
  return {
    ...cookieBase(request),
    maxAge: OAUTH_BROWSER_MAX_AGE_SECONDS,
  };
}
