import assert from "node:assert/strict";
import test from "node:test";

import { googleAuthorizeUrl } from "./google-authorize-url.mjs";

test("only https accounts.google.com authorize URLs are accepted", () => {
  const ok = googleAuthorizeUrl(
    "https://accounts.google.com/o/oauth2/v2/auth?client_id=x",
  );
  assert.ok(ok);
  assert.equal(new URL(ok).hostname, "accounts.google.com");
  assert.equal(googleAuthorizeUrl("https://evil.example/o/oauth2/v2/auth"), null);
  assert.equal(
    googleAuthorizeUrl("http://accounts.google.com/o/oauth2/v2/auth"),
    null,
  );
  assert.equal(
    googleAuthorizeUrl("https://accounts.google.com.evil.example/x"),
    null,
  );
  assert.equal(googleAuthorizeUrl("javascript:alert(1)"), null);
});
