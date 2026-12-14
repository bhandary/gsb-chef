import { NextRequest, NextResponse } from "next/server";

import {
  OAUTH_BROWSER_COOKIE,
  SESSION_COOKIE,
  authApiUrl,
  oauthBrowserCookieOptions,
  sessionCookieOptions,
} from "@/lib/auth-api";
import { publicUrl } from "@/lib/public-url.mjs";

export const dynamic = "force-dynamic";

function safeMessage(value: unknown): string {
  if (typeof value !== "string") return "Google sign-in failed.";
  const trimmed = value.trim();
  if (
    !trimmed ||
    trimmed.length > 200 ||
    /[\r\n]/.test(trimmed) ||
    trimmed.includes("eyJ")
  ) {
    return "Google sign-in failed.";
  }
  return trimmed;
}

function loginError(request: NextRequest, message: string) {
  const base = publicUrl(request.url, request.headers);
  const dest = new URL("/login", base);
  dest.searchParams.set("google_error", message);
  const response = NextResponse.redirect(dest);
  response.cookies.set(OAUTH_BROWSER_COOKIE, "", {
    ...oauthBrowserCookieOptions({ url: base.href }),
    maxAge: 0,
  });
  return response;
}

export async function GET(request: NextRequest) {
  const base = publicUrl(request.url, request.headers);
  if (request.nextUrl.searchParams.get("error")) {
    return loginError(request, "Google sign-in was cancelled.");
  }
  const code = request.nextUrl.searchParams.get("code");
  const state = request.nextUrl.searchParams.get("state");
  const binder = request.cookies.get(OAUTH_BROWSER_COOKIE)?.value || "";
  if (!code || !state || !binder) {
    return loginError(
      request,
      "Google sign-in could not be verified. Start again.",
    );
  }
  let upstream: Response;
  try {
    upstream = await fetch(`${authApiUrl()}/auth/google/callback`, {
      method: "POST",
      cache: "no-store",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ code, state, browser: binder }),
    });
  } catch {
    return loginError(request, "The account server is not running.");
  }
  const payload = (await upstream.json().catch(() => ({}))) as {
    token?: unknown;
    error?: unknown;
  };
  if (!upstream.ok || typeof payload.token !== "string" || !payload.token) {
    return loginError(request, safeMessage(payload.error));
  }
  const response = NextResponse.redirect(new URL("/", base));
  response.cookies.set(OAUTH_BROWSER_COOKIE, "", {
    ...oauthBrowserCookieOptions({ url: base.href }),
    maxAge: 0,
  });
  response.cookies.set(
    SESSION_COOKIE,
    payload.token,
    sessionCookieOptions({ url: base.href }),
  );
  return response;
}
