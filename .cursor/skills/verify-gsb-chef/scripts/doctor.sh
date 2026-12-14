#!/usr/bin/env bash
# Read-only check that the current verification instance is worth driving.
# Requires a minted session from scripts/mint-session.py (evidence/session.json).
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$SCRIPT_DIR/../../../.." && pwd)
CURRENT="$ROOT/verification-runs/current"
PORTS_PY="$SCRIPT_DIR/ports.py"

if [[ ! -f "$CURRENT/instance.json" ]]; then
  echo "No verification instance. Run scripts/launch.sh first." >&2
  exit 1
fi

python3 - "$CURRENT/instance.json" "$ROOT" "$PORTS_PY" <<'PY'
import json, os, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

instance_path, root, ports_py = sys.argv[1:]
data = json.load(open(instance_path))
problems = []

session_path = Path(data["evidence_dir"]) / "session.json"
if not session_path.is_file():
    problems.append(
        f"missing {session_path}; run scripts/mint-session.py before doctor"
    )
    print("DOCTOR FAIL")
    for item in problems:
        print(f"- {item}")
    sys.exit(1)

session = json.loads(session_path.read_text())
token = session.get("token") or session.get("cookie", {}).get("value")
email = session.get("email")
if not token or not email:
    problems.append("session.json is missing token or email")

head = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
if head != data["head"]:
    problems.append(f"git HEAD is {head}, launch recorded {data['head']}")

for name, leader in data["groups"].items():
    leader = int(leader)
    try:
        os.kill(leader, 0)
    except OSError:
        problems.append(f"{name} process group leader {leader} is not running")

raw = subprocess.check_output([sys.executable, ports_py, "listeners", "8000", "2024", "3000"], text=True)
rows = json.loads(raw)
by_port = {}
for row in rows:
    by_port.setdefault(int(row["port"]), []).append(row)

expected = {"auth": 8000, "langgraph": 2024, "web": 3000}
for name, port in expected.items():
    listeners = by_port.get(port, [])
    if not listeners:
        problems.append(f"nothing is listening on {port}")
        continue
    leader = int(data["groups"][name])
    owned = []
    for row in listeners:
        result = subprocess.run(
            [sys.executable, ports_py, "owned", str(row["pid"]), str(leader)],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            owned.append(row["pid"])
    if not owned:
        problems.append(
            f"port {port} listeners {[row['pid'] for row in listeners]} are not in the {name} group {leader}"
        )

def fetch(url, method="GET", payload=None, headers=None):
    req = urllib.request.Request(url, data=payload, method=method, headers=headers or {})
    if payload is not None and "content-type" not in {k.lower() for k in (headers or {})}:
        req.add_header("content-type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except urllib.error.URLError as exc:
        return 0, str(exc).encode()

# Unauthenticated checks: services refuse anonymous callers as expected.
status, body = fetch(data["urls"]["auth"] + "/auth/me")
if status != 401 or json.loads(body).get("error") != "Sign in required.":
    problems.append(f"auth /auth/me anonymous returned {status} {body[:120]!r}")

status, body = fetch(data["urls"]["langgraph"] + "/ok")
if status != 200 or json.loads(body).get("ok") is not True:
    problems.append(f"langgraph /ok returned {status} {body[:120]!r}")

status, body = fetch(
    data["urls"]["langgraph"] + "/assistants/search",
    method="POST",
    payload=b"{}",
)
rows = json.loads(body) if status == 200 else []
if status != 200 or not any(row.get("graph_id") == "agent" for row in rows):
    problems.append(f"langgraph assistants/search returned {status}")

status, body = fetch(data["urls"]["web"] + "/")
if status != 200 or b"<title>GSB Chef</title>" not in body:
    problems.append(f"web UI returned {status} without the GSB Chef title")

status, body = fetch(data["urls"]["web"] + "/api/auth/me")
if status != 401 or json.loads(body).get("error") != "Sign in required.":
    problems.append(f"web /api/auth/me anonymous returned {status} {body[:120]!r}")

status, body = fetch(data["urls"]["web"] + "/api/ok")
if status != 401 or json.loads(body).get("error") != "Sign in required.":
    problems.append(f"web /api/ok without a session returned {status} {body[:120]!r}")

# Authenticated session must be valid on auth and through the web proxy.
if token and email:
    status, body = fetch(
        data["urls"]["auth"] + "/auth/me",
        headers={"authorization": f"Bearer {token}"},
    )
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        parsed = {}
    if status != 200 or parsed.get("email") != email:
        problems.append(f"auth /auth/me with minted session returned {status} {body[:120]!r}")

    status, body = fetch(
        data["urls"]["web"] + "/api/auth/me",
        headers={"cookie": f"gsb_session={token}"},
    )
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        parsed = {}
    if status != 200 or parsed.get("email") != email:
        problems.append(f"web /api/auth/me with minted session returned {status} {body[:120]!r}")

    status, body = fetch(
        data["urls"]["web"] + "/api/ok",
        headers={"cookie": f"gsb_session={token}"},
    )
    if status != 200:
        problems.append(f"web /api/ok with minted session returned {status} {body[:120]!r}")

if problems:
    print("DOCTOR FAIL")
    for item in problems:
        print(f"- {item}")
    sys.exit(1)

print("DOCTOR OK")
print(f"head {head}")
print(f"run {data['run_dir']}")
print(f"groups {data['groups']}")
print(f"session_email {email}")
PY
