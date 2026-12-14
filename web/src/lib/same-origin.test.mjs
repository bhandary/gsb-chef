import assert from "node:assert/strict";
import test from "node:test";

import { isSameOrigin } from "./same-origin.mjs";

test("saving keys requires a matching Origin", () => {
  const url = "https://web.example/api/auth/keys";
  assert.equal(isSameOrigin(url, "https://web.example"), true);
  assert.equal(isSameOrigin(url, "https://web.example:443"), true);
  assert.equal(isSameOrigin(url, "https://evil.example"), false);
  assert.equal(isSameOrigin(url, null), false);
  assert.equal(isSameOrigin(url, ""), false);
});
