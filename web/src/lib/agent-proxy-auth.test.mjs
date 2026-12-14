import assert from "node:assert/strict";
import test from "node:test";

import { authorizeAgentProxy, headersForLangGraph } from "./agent-proxy-auth.mjs";

test("agent proxy rejects a request with no session cookie", async () => {
  let called = false;
  const decision = await authorizeAgentProxy({
    cookieHeader: "other=1",
    authApiUrl: "http://127.0.0.1:8000",
    fetchImpl: async () => {
      called = true;
      return { ok: true };
    },
  });
  assert.equal(called, false);
  assert.deepEqual(decision, {
    ok: false,
    status: 401,
    body: { error: "Sign in required." },
  });
});

test("agent proxy rejects a session the auth server does not accept", async () => {
  const decision = await authorizeAgentProxy({
    cookieHeader: "gsb_session=stale-token",
    authApiUrl: "http://127.0.0.1:8000",
    fetchImpl: async (url, init) => {
      assert.equal(url, "http://127.0.0.1:8000/auth/me");
      assert.equal(init.headers.authorization, "Bearer stale-token");
      return { ok: false };
    },
  });
  assert.equal(decision.ok, false);
  assert.equal(decision.status, 401);
});

test("agent proxy allows a session the auth server accepts", async () => {
  const decision = await authorizeAgentProxy({
    cookieHeader: "theme=light; gsb_session=live-token",
    authApiUrl: "http://127.0.0.1:8000",
    fetchImpl: async (_url, init) => {
      assert.equal(init.headers.authorization, "Bearer live-token");
      return { ok: true };
    },
  });
  assert.deepEqual(decision, { ok: true, sessionToken: "live-token" });
});

test("agent proxy fails closed when the auth server cannot be reached", async () => {
  const decision = await authorizeAgentProxy({
    cookieHeader: "gsb_session=live-token",
    authApiUrl: "http://127.0.0.1:8000",
    fetchImpl: async () => {
      throw new Error("connect ECONNREFUSED");
    },
  });
  assert.equal(decision.ok, false);
  assert.equal(decision.status, 401);
});

test("proxy forwards session and content headers, not cookie or authorization", () => {
  const headers = headersForLangGraph(
    new Headers({
      cookie: "gsb_session=abc",
      authorization: "Bearer stolen",
      "content-type": "application/json",
      accept: "text/event-stream",
      "Last-Event-ID": "42-0",
      "X-Auth-Scheme": "langsmith-api-key",
      Prefer: "return=minimal",
      "x-gsb-service-token": "should-not-forward",
      "x-api-key": "should-not-forward",
    }),
    "session-token",
  );
  assert.equal(headers.cookie, undefined);
  assert.equal(headers.authorization, undefined);
  assert.equal(headers["x-gsb-service-token"], undefined);
  assert.equal(headers["x-api-key"], undefined);
  assert.equal(headers["x-gsb-session"], "session-token");
  assert.equal(headers["content-type"], "application/json");
  assert.equal(headers.accept, "text/event-stream");
  assert.equal(headers["last-event-id"], "42-0");
  assert.equal(headers["x-auth-scheme"], "langsmith-api-key");
  assert.equal(headers.prefer, "return=minimal");
});
