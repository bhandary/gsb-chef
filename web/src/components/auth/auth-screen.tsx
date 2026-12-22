"use client";

import { useEffect, useState } from "react";

function GoogleMark() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="size-5 shrink-0"
    >
      <path
        fill="#4285F4"
        d="M23.49 12.27c0-.82-.07-1.64-.23-2.43H12v4.6h6.46a5.52 5.52 0 0 1-2.4 3.63v3h3.88c2.27-2.09 3.55-5.17 3.55-8.8Z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.97-1.07 7.96-2.93l-3.88-3c-1.08.74-2.47 1.16-4.08 1.16-3.13 0-5.79-2.11-6.74-4.96H1.27v3.09A12 12 0 0 0 12 24Z"
      />
      <path
        fill="#FBBC05"
        d="M5.26 14.27A7.2 7.2 0 0 1 4.88 12c0-.79.14-1.56.38-2.27V6.64H1.27A12 12 0 0 0 0 12c0 1.94.46 3.77 1.27 5.36l3.99-3.09Z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.76 0 3.34.61 4.59 1.8l3.44-3.44C17.96 1.14 15.24 0 12 0A12 12 0 0 0 1.27 6.64l3.99 3.09C6.21 6.86 8.87 4.75 12 4.75Z"
      />
    </svg>
  );
}

export function AuthScreen() {
  const [error, setError] = useState("");
  const [googleEnabled, setGoogleEnabled] = useState<boolean | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const message = params.get("google_error");
    if (message) {
      setError(message);
      params.delete("google_error");
      const next = params.toString();
      window.history.replaceState(
        null,
        "",
        next ? `${window.location.pathname}?${next}` : window.location.pathname,
      );
    }
    fetch("/api/auth/google")
      .then((response) => (response.ok ? response.json() : null))
      .then((body: { enabled?: boolean } | null) => {
        setGoogleEnabled(Boolean(body?.enabled));
      })
      .catch(() => setGoogleEnabled(false));
  }, []);

  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-[#f6f6f3] px-6 py-16">
      <div className="flex w-full max-w-md flex-col items-start">
        <p className="text-[0.7rem] font-medium tracking-[0.22em] text-[#9c9591] uppercase">
          Personal Kitchen
        </p>
        <h1 className="font-heading mt-4 text-5xl font-semibold tracking-tight text-[#1a1817]">
          GSB Chef
        </h1>
        <p className="mt-4 max-w-sm text-base leading-7 text-[#4f4b48]">
          Sign in with Google. Each account keeps its own encrypted API keys and
          recipe chats.
        </p>
        <div className="mt-10 flex w-full flex-col gap-4">
          {error ? <p className="text-destructive text-sm">{error}</p> : null}
          {googleEnabled === false ? (
            <p className="text-sm leading-6 text-[#686868]">
              Google sign-in is not configured. Set GOOGLE_CLIENT_ID and
              GOOGLE_CLIENT_SECRET on the auth server.
            </p>
          ) : googleEnabled === true ? (
            <a
              href="/api/auth/google/start"
              className="inline-flex min-h-12 w-full items-center justify-center gap-3 rounded-full border border-[#e1e1e1] bg-white px-5 text-sm font-medium text-[#1a1817] shadow-[0_1px_2px_rgba(26,24,23,0.06),0_8px_24px_rgba(26,24,23,0.06)]"
            >
              <GoogleMark />
              Continue with Google
            </a>
          ) : (
            <p className="text-sm text-[#686868]">Please wait</p>
          )}
          <p className="text-xs leading-5 text-[#686868]">
            Google is asked only for OpenID, email, and profile. GSB Chef does
            not read Gmail.
          </p>
        </div>
      </div>
    </div>
  );
}
