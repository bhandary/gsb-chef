import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";

const require = createRequire(process.env.WEB_PACKAGE);
const { chromium } = require("@playwright/test");

const base = process.env.VERIFY_BASE_URL;
const evidence = process.env.VERIFY_EVIDENCE;
const sessionPath = process.env.VERIFY_SESSION_FILE;
const dbPath = process.env.VERIFY_AUTH_DB;
const python = process.env.VERIFY_PYTHON || "python3";
const openaiKey = "sk-local-proof-0000";
const tavilyKey = "tvly-local-proof-0000";
const placeholder =
  "List leftover ingredients, for example rice, coconut, and curry leaves";

function write(name, value) {
  writeFileSync(`${evidence}/${name}`, value);
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const session = JSON.parse(readFileSync(sessionPath, "utf8"));
assert(session?.cookie?.value, "session.json is missing cookie.value");
assert(session.email, "session.json is missing email");

const browser = await chromium.launch({
  channel: "chrome",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
const context = await browser.newContext();
await context.addCookies([session.cookie]);
const page = await context.newPage();

try {
  await page.goto(base + "/", { waitUntil: "domcontentloaded" });
  await page.getByRole("heading", { name: "GSB Chef" }).waitFor({ timeout: 30000 });
  await page.getByPlaceholder(placeholder).waitFor({ timeout: 30000 });

  const me = await page.request.get(base + "/api/auth/me");
  const meBody = await me.json();
  write("keys-me.json", JSON.stringify({ status: me.status(), body: meBody }, null, 2) + "\n");
  assert(me.status() === 200 && meBody.email === session.email, "/api/auth/me after mint failed");

  await page.getByRole("button", { name: "API key settings" }).click();
  await page.getByRole("heading", { name: "Recipe API keys" }).waitFor();
  await page.getByText("OpenAI: not set").waitFor();
  await page.getByText("Tavily: not set").waitFor();
  await page.screenshot({ path: `${evidence}/keys-form-empty.png`, fullPage: true });

  await page.getByLabel("OpenAI API key").fill("sk-cancel-not-used");
  await page.getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("button", { name: "API key settings" }).click();
  await page.getByText("OpenAI: not set").waitFor();

  await page.getByLabel("OpenAI API key").fill(openaiKey);
  await page.getByLabel("Tavily API key").fill(tavilyKey);
  const saveResponse = page.waitForResponse(
    (response) =>
      response.url().includes("/api/auth/keys") &&
      response.request().method() === "PUT",
  );
  await page.getByRole("button", { name: "Save" }).click();
  const put = await saveResponse;
  const putBody = await put.json();
  write(
    "keys-put.json",
    JSON.stringify({ status: put.status(), body: putBody }, null, 2) + "\n",
  );
  assert(put.status() === 200, `PUT /api/auth/keys failed: ${put.status()}`);
  assert(
    !JSON.stringify(putBody).includes(openaiKey) &&
      !JSON.stringify(putBody).includes(tavilyKey),
    "PUT response echoed a stand-in key",
  );

  await page.getByPlaceholder(placeholder).waitFor({ timeout: 10000 });
  await page.getByRole("button", { name: "API key settings" }).click();
  await page.getByText("OpenAI: set (…0000)").waitFor();
  await page.getByText("Tavily: set (…0000)").waitFor();
  await page.screenshot({ path: `${evidence}/keys-form-set.png`, fullPage: true });

  const keysGet = await page.request.get(base + "/api/auth/keys");
  const keysBody = await keysGet.json();
  write(
    "keys-get.json",
    JSON.stringify({ status: keysGet.status(), body: keysBody }, null, 2) + "\n",
  );
  assert(keysGet.status() === 200, "GET /api/auth/keys failed");
  assert(keysBody?.openai?.set === true && keysBody?.openai?.last4 === "0000", "OpenAI not set");
  assert(keysBody?.tavily?.set === true && keysBody?.tavily?.last4 === "0000", "Tavily not set");
  assert(
    !JSON.stringify(keysBody).includes(openaiKey) &&
      !JSON.stringify(keysBody).includes(tavilyKey),
    "GET /api/auth/keys contained a stand-in key",
  );

  const dbScript = `
import hashlib, sqlite3, sys
from pathlib import Path
db, user_id, token, openai, tavily, out = sys.argv[1:7]
user_id = int(user_id)
conn = sqlite3.connect(db)
row = conn.execute(
    """SELECT user_id, openai_ciphertext, tavily_ciphertext, openai_last4, tavily_last4
       FROM user_api_keys WHERE user_id = ?""",
    (user_id,),
).fetchone()
conn.close()
if row is None:
    raise SystemExit("user_api_keys row missing")
uid, oc, tc, ol4, tl4 = row
if not oc or not tc:
    raise SystemExit("ciphertext missing")
if ol4 != "0000" or tl4 != "0000":
    raise SystemExit(f"last4 mismatch {ol4!r} {tl4!r}")
if openai in oc or tavily in tc or openai in tc or tavily in oc:
    raise SystemExit("ciphertext contains plaintext stand-in")
raw = Path(db).read_bytes()
if openai.encode() in raw or tavily.encode() in raw:
    raise SystemExit("auth.db contains plaintext stand-in key")
if token.encode() in raw:
    raise SystemExit("auth.db contains raw session token")
token_hash = hashlib.sha256(token.encode()).hexdigest()
Path(out).write_text(
    "\\n".join([
        f"user_id={uid}",
        f"openai_last4={ol4}",
        f"tavily_last4={tl4}",
        f"openai_ciphertext_len={len(oc)}",
        f"tavily_ciphertext_len={len(tc)}",
        f"openai_ciphertext_prefix={oc[:24]}…",
        f"tavily_ciphertext_prefix={tc[:24]}…",
        f"session_token_hash_present={token_hash.encode() in raw}",
        "plaintext_openai_absent=true",
        "plaintext_tavily_absent=true",
        "raw_session_token_absent=true",
        "",
    ])
)
print(f"openai_len={len(oc)} tavily_len={len(tc)}")
`;

  const dbCheck = spawnSync(
    python,
    [
      "-",
      dbPath,
      String(session.user_id),
      session.cookie.value,
      openaiKey,
      tavilyKey,
      `${evidence}/keys-db-rows.txt`,
    ],
    { input: dbScript, encoding: "utf8" },
  );
  if (dbCheck.status !== 0) {
    throw new Error(`SQLite proof failed: ${dbCheck.stderr || dbCheck.stdout}`);
  }

  write(
    "keys-proof.txt",
    [
      "provider-keys proof",
      `email=${session.email}`,
      `user_id=${session.user_id}`,
      "saved OpenAI and Tavily stand-in keys through the gear form",
      "GET /api/auth/keys reports set with last4 0000 and no plaintext",
      "user_api_keys holds ciphertext only",
      `screenshots=${evidence}/keys-form-empty.png ${evidence}/keys-form-set.png`,
      "",
    ].join("\n"),
  );

  console.log("DRIVE PROVIDER KEYS OK");
  console.log(`evidence ${evidence}`);
  console.log(`keys-get last4 openai=${keysBody.openai.last4} tavily=${keysBody.tavily.last4}`);
  console.log(`db ${dbCheck.stdout.trim()}`);
} finally {
  await browser.close();
}
