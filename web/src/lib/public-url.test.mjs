import assert from "node:assert/strict";
import test from "node:test";

import { publicUrl } from "./public-url.mjs";

function headers(entries) {
  return {
    get(name) {
      const key = String(name).toLowerCase();
      for (const [k, v] of Object.entries(entries)) {
        if (k.toLowerCase() === key) return v;
      }
      return null;
    },
  };
}

test("forwarded host and proto win over the bind address", () => {
  const url = publicUrl(
    "https://localhost:3000/api/auth/google/callback?code=1",
    headers({
      "x-forwarded-host": "web-production-346c6.up.railway.app",
      "x-forwarded-proto": "https",
    }),
  );
  assert.equal(
    url.href,
    "https://web-production-346c6.up.railway.app/api/auth/google/callback?code=1",
  );
});

test("Host header is used when x-forwarded-host is absent", () => {
  const url = publicUrl(
    "http://localhost:3000/login",
    headers({
      host: "web.example:8443",
      "x-forwarded-proto": "https",
    }),
  );
  assert.equal(url.href, "https://web.example:8443/login");
});

test("falls back to request.url when no host headers are present", () => {
  const url = publicUrl("https://localhost:3000/api/auth/keys", headers({}));
  assert.equal(url.href, "https://localhost:3000/api/auth/keys");
});

test("first comma-separated forwarded value is used", () => {
  const url = publicUrl(
    "http://127.0.0.1:3000/",
    headers({
      "x-forwarded-host": "app.example, internal.example",
      "x-forwarded-proto": "https, http",
    }),
  );
  assert.equal(url.href, "https://app.example/");
});

test("local development 127.0.0.1:3000 is unchanged", () => {
  const url = publicUrl(
    "http://127.0.0.1:3000/api/auth/google/callback",
    headers({ host: "127.0.0.1:3000" }),
  );
  assert.equal(url.href, "http://127.0.0.1:3000/api/auth/google/callback");
});

test("malformed host is ignored", () => {
  const url = publicUrl(
    "https://localhost:3000/",
    headers({
      "x-forwarded-host": "evil.example/path@x",
      "x-forwarded-proto": "https",
    }),
  );
  assert.equal(url.href, "https://localhost:3000/");
});

test("unknown forwarded proto is ignored", () => {
  const url = publicUrl(
    "https://localhost:3000/",
    headers({
      "x-forwarded-host": "web.example",
      "x-forwarded-proto": "javascript",
    }),
  );
  assert.equal(url.href, "https://web.example/");
});
