import os
from flask import Blueprint, Response

hooks_bp = Blueprint('hooks', __name__)

@hooks_bp.get('/get-hook-script')
def get_hook_script():
    """Return the managed pre-commit hook script. Frontend installs this.
    Script respects repo config and calls backend /code-review.
    """
    server_backend = os.getenv('SERVER_BACKEND', 'http://10.10.240.8:30015/code-review')
    local_backend = os.getenv('LOCAL_BACKEND', 'http://127.0.0.1:3000/code-review')
    header = '# thiCodingAssistant managed pre-commit hook'
    script = f"""#!/bin/sh
{header}

echo "[HOOK] Pre-commit hook starting..." >&2

GIT_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
if [ -z "$GIT_ROOT" ]; then
  echo "[HOOK] Error: not in a git repository" >&2
  exit 0
fi
cd "$GIT_ROOT" || exit 0
export GIT_WORK_TREE="$GIT_ROOT"
export GIT_DIR="$GIT_ROOT/.git"

HOOK_ENABLED=$(git config --file "$GIT_ROOT/.git/config" --get cat.precommit-enabled 2>/dev/null)
if [ "$HOOK_ENABLED" != "true" ]; then
  echo "[HOOK] Pre-commit disabled - allowing commit" >&2
  exit 0
fi

STAGED_FILES=$(git diff --cached --name-only --diff-filter=ACMRT)
if [ -z "$STAGED_FILES" ]; then
  echo "[HOOK] No staged files to review" >&2
  exit 0
fi

# Status file in .git (not tracked by repo)
STATUS_DIR="$GIT_ROOT/.git/thi-cat"
STATUS_FILE="$STATUS_DIR/precommit.json"
mkdir -p "$STATUS_DIR" 2>/dev/null || true

# Emit 'started' event
FILES_JSON=$(printf '%s\n' $STAGED_FILES | awk '{{printf (NR==1?"\"%s\"":" ,\"%s\""), $0}} END{{print ""}}')
echo "{{\"event\":\"started\",\"files\":[ $FILES_JSON ]}}" > "$STATUS_FILE"

if ! command -v curl >/dev/null 2>&1; then
  echo "[HOOK] Warning: curl not found. Allowing commit." >&2
  echo "{{\"status\":\"OK\",\"warnings\":[\"curl not found; allowing commit\"]}}" > "$STATUS_FILE"
  exit 0
fi

for FILE in $STAGED_FILES; do
  echo "[HOOK] Reviewing: $FILE" >&2
  CONTENT=$(git show ":$FILE" 2>/dev/null)
  if [ -z "$CONTENT" ]; then
    echo "[HOOK] Warning: Could not read staged content for $FILE" >&2
    continue
  fi
  # Escape JSON properly while preserving newlines
  ESC_CONTENT=$(printf '%s' "$CONTENT" | sed 's/\\\\/\\\\\\\\/g; s/"/\\\"/g' | awk '{{printf "%s\\n", $0}}' | tr -d '\\n')
  PAYLOAD="{{\"code\":\"$ESC_CONTENT\",\"path\":\"$FILE\"}}"

  RESP=$(curl -s -w "\n%{{http_code}}" -X POST "{server_backend}" -H "Content-Type: application/json" -d "$PAYLOAD" --connect-timeout 5 --max-time 45 2>&1)
  CODE=$(echo "$RESP" | tail -n1)
  BODY=$(echo "$RESP" | sed '$d')

  if [ "$CODE" != "200" ]; then
    echo "[HOOK] Server backend unavailable, trying local..." >&2
    RESP=$(curl -s -w "\n%{{http_code}}" -X POST "{local_backend}" -H "Content-Type: application/json" -d "$PAYLOAD" --connect-timeout 5 --max-time 45 2>&1)
    CODE=$(echo "$RESP" | tail -n1)
    BODY=$(echo "$RESP" | sed '$d')
  fi

  if [ "$CODE" != "200" ]; then
    echo "[HOOK] Warning: Backend unavailable (HTTP $CODE). Allowing commit." >&2
    echo "{{\"status\":\"OK\",\"warnings\":[\"Backend unavailable (HTTP $CODE); allowing commit\"]}}" > "$STATUS_FILE"
    exit 0
  fi

  echo "$BODY" | grep -E -q '"status"[[:space:]]*:[[:space:]]*"FAILED"'
  if [ $? -eq 0 ]; then
    echo "[HOOK] Blocking commit due to critical issues in $FILE" >&2
    echo "$BODY" >&2
    printf "%s" "$BODY" > "$STATUS_FILE"
    exit 1
  fi
done

echo "[HOOK] Review OK. Allowing commit." >&2
echo '{{"status":"OK"}}' > "$STATUS_FILE"
exit 0
"""
    return Response(script, mimetype='text/plain')
