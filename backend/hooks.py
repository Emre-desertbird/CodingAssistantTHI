import os
from flask import Blueprint, Response

hooks_bp = Blueprint('hooks', __name__)

@hooks_bp.get('/get-hook-script')
def get_hook_script():
    """Return the managed pre-commit hook script. Frontend installs this.
    Script respects repo config and calls backend /code-review.
    """
    # Get port from environment variables
    port = os.getenv("PORT", os.getenv("BACKEND_PORT", "3000"))
    server_backend_port = os.getenv('SERVER_BACKEND_PORT', '30016')
    server_backend = os.getenv('SERVER_BACKEND', f'http://10.10.240.8:{server_backend_port}/code-review')
    local_backend = os.getenv('LOCAL_BACKEND', f'http://127.0.0.1:{port}/code-review')
    
    # Use regular string to avoid f-string escaping nightmares with shell commands
    script = """#!/bin/sh
# thiCodingAssistant managed pre-commit hook
# HOOK_VERSION=1.0.2
# Configuration (filled at runtime by backend)
SERVER_BACKEND="PLACEHOLDER_SERVER_BACKEND"
LOCAL_BACKEND="PLACEHOLDER_LOCAL_BACKEND"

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
FILES_JSON=""
for F in $STAGED_FILES; do
  F_ESC=$(printf '%s' "$F" | sed 's/\\\\/\\\\\\\\/g; s/"/\\\"/g')
  if [ -z "$FILES_JSON" ]; then
    FILES_JSON="\\"$F_ESC\\""
  else
    FILES_JSON="$FILES_JSON ,\\"$F_ESC\\""
  fi
done
echo "{\\"event\\":\\"started\\",\\"files\\\":[ $FILES_JSON ]}" > "$STATUS_FILE"

if ! command -v curl >/dev/null 2>&1; then
  echo "[HOOK] Warning: curl not found. Allowing commit." >&2
  echo "{\\"status\\":\\"OK\\",\\"warnings\\":[\\"curl not found; allowing commit\\"]}" > "$STATUS_FILE"
  exit 0
fi

for FILE in $STAGED_FILES; do
  # Skip generated files, minified files, and common binary/data files
  case "$FILE" in
    *.min.js|*.min.css|*.map|*.lock|*.log|*.pyc|*.pyo|*.exe|*.dll|*.so|*.dylib|*.bin|*.dat|*.sqlite|*.db)
      echo "[HOOK] Skipping generated/binary file: $FILE" >&2
      continue
      ;;
    *.css|*.scss|*.less|*.html|*.xml)
      echo "[HOOK] Skipping markup/style file: $FILE" >&2
      continue
      ;;
    *node_modules/*|*venv/*|*.venv/*|*__pycache__/*|*dist/*|*build/*|*.git/*|*media/assets/*)
      echo "[HOOK] Skipping dependency/build file: $FILE" >&2
      continue
      ;;
  esac
  
  echo "[HOOK] Reviewing: $FILE" >&2
  
  # Update status: reviewing file
  echo "{\"event\":\"reviewing\",\"file\":\"$FILE\",\"message\":\"Analyzing code...\"}" > "$STATUS_FILE"
  
  CONTENT=$(git show ":$FILE" 2>/dev/null)
  if [ -z "$CONTENT" ]; then
    echo "[HOOK] Warning: Could not read staged content for $FILE" >&2
    continue
  fi
  
  # Check file size (skip files larger than 100KB)
  CONTENT_SIZE=$(printf '%s' "$CONTENT" | wc -c)
  if [ "$CONTENT_SIZE" -gt 102400 ]; then
    echo "[HOOK] Skipping large file (${CONTENT_SIZE} bytes): $FILE" >&2
    echo '{"event":"file_skipped","file":"'"$FILE"'","reason":"File too large ('"$CONTENT_SIZE"' bytes)"}' > "$STATUS_FILE"
    continue
  fi
  
  # Encode content as base64 (Windows compatible)
  CONTENT_B64=$(printf '%s' "$CONTENT" | base64 -w 0 2>/dev/null || printf '%s' "$CONTENT" | base64 | tr -d '\\r\\n')
  FILE_ESC=$(printf '%s' "$FILE" | sed 's/\\\\/\\\\\\\\/g; s/"/\\\\"/g')
  
  # Build JSON payload and pipe to curl (avoids shell quoting issues)
  PAYLOAD="{\\"code_b64\\":\\"$CONTENT_B64\\",\\"path\\":\\"$FILE_ESC\\"}"
  echo "$PAYLOAD" | curl -s -w "\\n%{http_code}" -X POST "$SERVER_BACKEND" -H "Content-Type: application/json" -d @- --connect-timeout 5 --max-time 60 > /tmp/precommit_resp_$$ 2>&1
  RESP=$(cat /tmp/precommit_resp_$$)
  rm -f /tmp/precommit_resp_$$
  CODE=$(echo "$RESP" | tail -n1)
  BODY=$(echo "$RESP" | sed '$d')

  if [ "$CODE" != "200" ]; then
    echo "[HOOK] Server backend unavailable, trying local..." >&2
    echo "$PAYLOAD" | curl -s -w "\\n%{http_code}" -X POST "$LOCAL_BACKEND" -H "Content-Type: application/json" -d @- --connect-timeout 5 --max-time 60 > /tmp/precommit_resp_$$ 2>&1
    RESP=$(cat /tmp/precommit_resp_$$)
    rm -f /tmp/precommit_resp_$$
    CODE=$(echo "$RESP" | tail -n1)
    BODY=$(echo "$RESP" | sed '$d')
  fi

  if [ "$CODE" != "200" ]; then
    echo "[HOOK] Warning: Backend unavailable (HTTP $CODE). Allowing commit." >&2
    echo "[HOOK] Tip: If you want to disable pre-commit checks, toggle it off in the VS Code extension." >&2
    echo "{\"status\":\"OK\",\"warnings\":[\"Backend unavailable (HTTP $CODE); allowing commit. Backend may be down or extension may not be running.\"]}" > "$STATUS_FILE"
    exit 0
  fi

  echo "$BODY" | grep -E -q '\\"status\\"[[:space:]]*:[[:space:]]*\\"FAILED\\"'
  if [ $? -eq 0 ]; then
    echo "[HOOK] Blocking commit due to critical issues in $FILE" >&2
    echo "$BODY" >&2
    
    # Provide helpful suggestions
    echo "" >&2
    echo "=== HOW TO FIX ===" >&2
    echo "1. Fix the issues manually in your editor" >&2
    echo "2. Use VS Code extension: Open the Coding Assistant chat panel to see actionable fixes" >&2
    echo "3. To commit anyway: git commit --no-verify (NOT recommended)" >&2
    echo "4. To disable pre-commit checks: Toggle off in VS Code extension" >&2
    echo "" >&2
    
    # Update status with failure details AND file path for UI to open
    printf "%s" "$BODY" | sed "s/}/,\\"file_path\\":\\"$FILE_ESC\\"}/" > "$STATUS_FILE"
    exit 1
  fi
  
  # Update status: file passed review
  echo "{\\"event\\":\\"file_ok\\",\\"file\\":\\"$FILE\\",\\"message\\":\\"✓ Passed review\\"}" > "$STATUS_FILE"
done

echo "[HOOK] Review OK. Allowing commit." >&2
echo "{\\"status\\":\\"OK\\",\\"message\\":\\"✓ All files passed review\\"}" > "$STATUS_FILE"
exit 0
"""
    
    # Substitute placeholders with actual backend URLs
    script = script.replace('PLACEHOLDER_SERVER_BACKEND', server_backend)
    script = script.replace('PLACEHOLDER_LOCAL_BACKEND', local_backend)
    
    # Ensure LF only (no CRLF) to avoid shell parsing issues on Windows Git Bash
    script = script.replace('\r\n', '\n')
    
    return Response(script, mimetype='text/plain')

