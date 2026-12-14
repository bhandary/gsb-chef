#!/usr/bin/env bash
# Drive the Settings API key form with a minted local session.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$SCRIPT_DIR/../../../.." && pwd)
CURRENT="$ROOT/verification-runs/current"

if [[ ! -f "$CURRENT/instance.json" ]]; then
  echo "No verification instance. Run scripts/launch.sh first." >&2
  exit 1
fi

eval "$(python3 - "$CURRENT/instance.json" <<'PY'
import json, shlex, sys
from pathlib import Path
data = json.load(open(sys.argv[1]))
session = Path(data["evidence_dir"]) / "session.json"
if not session.is_file():
    raise SystemExit("Missing evidence/session.json. Run scripts/mint-session.py first.")
print(f"EVIDENCE={shlex.quote(data['evidence_dir'])}")
print(f"BASE={shlex.quote(data['urls']['web'])}")
print(f"SESSION={shlex.quote(str(session))}")
print(f"DB={shlex.quote(data['db'])}")
PY
)"

WEB_PACKAGE="$ROOT/web/package.json" \
  VERIFY_BASE_URL="$BASE" \
  VERIFY_EVIDENCE="$EVIDENCE" \
  VERIFY_SESSION_FILE="$SESSION" \
  VERIFY_AUTH_DB="$DB" \
  VERIFY_PYTHON="$ROOT/.venv/bin/python" \
  node "$SCRIPT_DIR/drive-provider-keys.mjs"
