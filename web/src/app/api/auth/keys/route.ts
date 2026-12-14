import { cookies } from "next/headers";

import { SESSION_COOKIE, authApiUrl } from "@/lib/auth-api";
import { publicUrl } from "@/lib/public-url.mjs";
import { isSameOrigin } from "@/lib/same-origin.mjs";

export const dynamic = "force-dynamic";

async function proxy(
  method: string,
  token: string,
  body?: string,
): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${authApiUrl()}/auth/keys`, {
      method,
      cache: "no-store",
      headers: {
        authorization: `Bearer ${token}`,
        ...(body !== undefined ? { "content-type": "application/json" } : {}),
      },
      body,
    });
  } catch {
    return Response.json(
      { error: "The account server is not running." },
      { status: 503 },
    );
  }
  const payload = (await response.json().catch(() => ({}))) as Record<
    string,
    unknown
  >;
  return Response.json(payload, { status: response.status });
}

async function sessionToken() {
  const jar = await cookies();
  return jar.get(SESSION_COOKIE)?.value || "";
}

export async function GET() {
  const token = await sessionToken();
  if (!token) {
    return Response.json({ error: "Sign in required." }, { status: 401 });
  }
  return proxy("GET", token);
}

export async function PUT(request: Request) {
  if (
    !isSameOrigin(
      publicUrl(request.url, request.headers).href,
      request.headers.get("origin"),
    )
  ) {
    return Response.json({ error: "Forbidden." }, { status: 403 });
  }
  const token = await sessionToken();
  if (!token) {
    return Response.json({ error: "Sign in required." }, { status: 401 });
  }
  return proxy("PUT", token, await request.text());
}
