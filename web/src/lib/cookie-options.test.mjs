import assert from "node:assert/strict";
import test from "node:test";

import { cookieSecure } from "./cookie-options.mjs";

test("session cookies are not Secure on local http", () => {
  assert.equal(
    cookieSecure("http://localhost:3000/api/auth/google/callback", ""),
    false,
  );
  assert.equal(
    cookieSecure("http://127.0.0.1:3000/", "https://example.com"),
    false,
  );
  assert.equal(
    cookieSecure("https://example.com/", "http://localhost:3000"),
    false,
  );
});

test("session cookies are Secure on https origins", () => {
  assert.equal(
    cookieSecure(
      "https://web-production-346c6.up.railway.app/api/auth/google/callback",
      "https://web-production-346c6.up.railway.app",
    ),
    true,
  );
  assert.equal(cookieSecure("", "https://example.com"), true);
});
