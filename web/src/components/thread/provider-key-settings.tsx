"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { PasswordInput } from "@/components/ui/password-input";
import { KeyStatus, keysAreReady, missingKeyNames } from "@/lib/provider-keys";

function maskLabel(name: string, status: KeyStatus | null) {
  const field = name === "OpenAI" ? status?.openai : status?.tavily;
  if (!field?.set) return `${name}: not set`;
  return `${name}: set (…${field.last4 || "****"})`;
}

export function ProviderKeySettings({
  open,
  onOpenChange,
}: {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  const [internalOpen, setInternalOpen] = useState(false);
  const isOpen = open ?? internalOpen;
  const setOpen = onOpenChange ?? setInternalOpen;
  const [status, setStatus] = useState<KeyStatus | null>(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  const loadStatus = useCallback(async () => {
    const response = await fetch("/api/auth/keys", { cache: "no-store" });
    if (!response.ok) {
      setStatus(null);
      return;
    }
    const body = (await response.json()) as KeyStatus;
    setStatus(body);
  }, []);

  useEffect(() => {
    loadStatus().catch(() => setStatus(null));
  }, [loadStatus, isOpen]);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formEl = event.currentTarget;
    setError("");
    const form = new FormData(formEl);
    const openai = String(form.get("openai") || "");
    const tavily = String(form.get("tavily") || "");
    const payload: { openai?: string; tavily?: string } = {};
    if (openai) payload.openai = openai;
    if (tavily) payload.tavily = tavily;
    if (!Object.keys(payload).length) {
      setOpen(false);
      return;
    }
    setPending(true);
    try {
      const response = await fetch("/api/auth/keys", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      });
      const body = (await response.json().catch(() => ({}))) as {
        error?: string;
      } & Partial<KeyStatus>;
      if (!response.ok) {
        setError(body.error || "Could not save API keys.");
        return;
      }
      if (body.openai && body.tavily) {
        setStatus({ openai: body.openai, tavily: body.tavily });
      } else {
        await loadStatus();
      }
      formEl.reset();
      setOpen(false);
    } catch {
      setError("Could not save API keys. Please try again.");
    } finally {
      setPending(false);
    }
  };

  const removeKey = async (name: "openai" | "tavily") => {
    setError("");
    setPending(true);
    try {
      const response = await fetch("/api/auth/keys", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ [name]: "" }),
      });
      const body = (await response.json().catch(() => ({}))) as {
        error?: string;
      } & Partial<KeyStatus>;
      if (!response.ok) {
        setError(body.error || "Could not remove that API key.");
        return;
      }
      if (body.openai && body.tavily) {
        setStatus({ openai: body.openai, tavily: body.tavily });
      } else {
        await loadStatus();
      }
    } catch {
      setError("Could not remove that API key. Please try again.");
    } finally {
      setPending(false);
    }
  };

  return (
    <>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label="API key settings"
        onClick={() => setOpen(true)}
      >
        <Settings className="size-5" />
      </Button>
      {isOpen ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <form
            onSubmit={onSubmit}
            className="bg-card flex w-full max-w-md flex-col gap-4 rounded-lg border p-6 shadow-lg"
          >
            <div className="flex flex-col gap-1">
              <h2 className="text-lg font-semibold">Recipe API keys</h2>
              <p className="text-muted-foreground text-sm">
                Keys are stored on your account, encrypted, and used only for
                your recipe requests. This form never shows a saved key. Paste a
                new value to add or replace one.
              </p>
            </div>
            <p className="text-sm">{maskLabel("OpenAI", status)}</p>
            <div className="flex flex-col gap-2">
              <Label htmlFor="openai">OpenAI API key</Label>
              <PasswordInput
                id="openai"
                name="openai"
                autoComplete="off"
                placeholder="sk-... (leave blank to keep the current key)"
                className="bg-card"
              />
              {status?.openai.set ? (
                <Button
                  type="button"
                  variant="outline"
                  disabled={pending}
                  onClick={() => removeKey("openai")}
                >
                  Remove OpenAI key
                </Button>
              ) : null}
            </div>
            <p className="text-sm">{maskLabel("Tavily", status)}</p>
            <div className="flex flex-col gap-2">
              <Label htmlFor="tavily">Tavily API key</Label>
              <PasswordInput
                id="tavily"
                name="tavily"
                autoComplete="off"
                placeholder="tvly-... (leave blank to keep the current key)"
                className="bg-card"
              />
              {status?.tavily.set ? (
                <Button
                  type="button"
                  variant="outline"
                  disabled={pending}
                  onClick={() => removeKey("tavily")}
                >
                  Remove Tavily key
                </Button>
              ) : null}
            </div>
            {error ? <p className="text-destructive text-sm">{error}</p> : null}
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setOpen(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={pending}
              >
                {pending ? "Please wait" : "Save"}
              </Button>
            </div>
          </form>
        </div>
      ) : null}
    </>
  );
}

export function MissingKeysPrompt({
  onOpenSettings,
  refreshToken,
}: {
  onOpenSettings: () => void;
  refreshToken?: boolean;
}) {
  const [status, setStatus] = useState<KeyStatus | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/auth/keys", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : null))
      .then((body: KeyStatus | null) => {
        if (!cancelled) setStatus(body);
      })
      .catch(() => {
        if (!cancelled) setStatus(null);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshToken]);

  if (!status || keysAreReady(status)) return null;
  const missing = missingKeyNames(status);
  return (
    <div
      role="status"
      className="border-destructive/40 bg-destructive/5 mx-auto mb-4 w-full max-w-3xl rounded-lg border px-4 py-3 text-sm"
    >
      <p>
        Add your {missing.join(" and ")} API{" "}
        {missing.length === 1 ? "key" : "keys"} in{" "}
        <button
          type="button"
          className="font-medium underline underline-offset-2"
          onClick={onOpenSettings}
        >
          Settings
        </button>{" "}
        before asking for recipes. The chef uses only the keys on your account.
      </p>
    </div>
  );
}

export function LogoutButton() {
  const [pending, setPending] = useState(false);
  return (
    <Button
      type="button"
      variant="outline"
      disabled={pending}
      onClick={() => {
        setPending(true);
        fetch("/api/auth/logout", { method: "POST" }).finally(() => {
          window.location.assign("/");
        });
      }}
    >
      Sign out
    </Button>
  );
}
