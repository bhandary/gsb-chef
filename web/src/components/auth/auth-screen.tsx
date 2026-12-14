"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";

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
    <div className="flex min-h-screen w-full items-center justify-center p-4">
      <div className="bg-card flex w-full max-w-md flex-col rounded-lg border shadow-lg">
        <div className="flex flex-col gap-2 border-b p-6">
          <h1 className="font-heading text-xl font-semibold tracking-tight">
            GSB Chef
          </h1>
          <p className="text-muted-foreground text-sm">
            Sign in with your Google account to ask for GSB Konkani recipes.
          </p>
        </div>
        <div className="bg-muted/50 flex flex-col gap-4 p-6">
          {error ? <p className="text-destructive text-sm">{error}</p> : null}
          {googleEnabled === false ? (
            <p className="text-muted-foreground text-sm">
              Google sign-in is not configured. Set GOOGLE_CLIENT_ID and
              GOOGLE_CLIENT_SECRET on the auth server.
            </p>
          ) : googleEnabled === true ? (
            <Button
              variant="outline"
              className="bg-card"
              asChild
            >
              <a href="/api/auth/google/start">Sign in with Google</a>
            </Button>
          ) : (
            <p className="text-muted-foreground text-sm">Please wait</p>
          )}
        </div>
      </div>
    </div>
  );
}
