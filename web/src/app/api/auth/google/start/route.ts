import { NextRequest, NextResponse } from "next/server";

import {
  OAUTH_BROWSER_COOKIE,
  authApiUrl,
  oauthBrowserCookieOptions,
} from "@/lib/auth-api";
import { googleAuthorizeUrl } from "@/lib/google-authorize-url.mjs";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  let response: Response;
  try {
    response = await fetch(`${authApiUrl()}/auth/google/start`, {
      cache: "no-store",
      headers: { accept: "application/json" },
    });
  } catch {
    return Response.json(
      { error: "The account server is not running." },
      { status: 503 },
    );
  }
  const body = (await response.json().catch(() => ({}))) as {
    url?: unknown;
    browser?: unknown;
  };
  const url = googleAuthorizeUrl(body.url);
  const binder = typeof body.browser === "string" ? body.browser.trim() : "";
  if (!response.ok || !url || !binder) {
    return Response.json(
      { error: "Google sign-in is not configured." },
      { status: response.status || 404 },
    );
  }
  const redirect = NextResponse.redirect(url);
  redirect.cookies.set(
    OAUTH_BROWSER_COOKIE,
    binder,
    oauthBrowserCookieOptions(request),
  );
  return redirect;
}
