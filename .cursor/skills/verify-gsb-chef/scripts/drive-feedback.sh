#!/usr/bin/env bash
# Drive thumbs feedback on a seeded chef reply. Requires mint-session.py first.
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
PY
)"

WEB_PACKAGE="$ROOT/web/package.json" \
  VERIFY_BASE_URL="$BASE" \
  VERIFY_SESSION_FILE="$SESSION" \
  VERIFY_EVIDENCE="$EVIDENCE" \
  node "$SCRIPT_DIR/drive-feedback.mjs"
