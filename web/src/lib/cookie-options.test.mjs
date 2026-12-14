import assert from "node:assert/strict";
import test from "node:test";

import { cookieSecure } from "./cookie-options.mjs";

test("session cookies are not Secure on local http", () => {
  assert.equal(
    cookieSecure("http://localhost:3000/api/auth/google/callback"),
    false,
  );
  assert.equal(cookieSecure("http://127.0.0.1:3000/"), false);
});

test("https stays Secure even when APP_BASE_URL is localhost", () => {
  assert.equal(
    cookieSecure("https://example.com/", "http://localhost:3000"),
    true,
  );
  assert.equal(
    cookieSecure(
      "https://web-production-346c6.up.railway.app/api/auth/google/callback",
    ),
    true,
  );
  assert.equal(cookieSecure(""), true);
});
