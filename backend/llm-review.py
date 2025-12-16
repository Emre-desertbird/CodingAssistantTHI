import sys
import os
import subprocess
import requests
import json
import time
from typing import List, Tuple, Optional

# --- Configuration ---
# Preferred endpoints (server-first, then local). You can override via env vars.
SERVER_BACKEND = os.getenv("CAT_SERVER_BACKEND", "http://10.10.240.8:30015")
LOCAL_BACKEND = os.getenv("CAT_LOCAL_BACKEND", "http://127.0.0.1:3000")
PREFERRED_ENDPOINTS = [f"{SERVER_BACKEND}/code-review", f"{LOCAL_BACKEND}/code-review"]

# Token/word limits to avoid overwhelming LLM context windows
# Rough estimate: 1 token ≈ 4 characters, so 4000 tokens ≈ 16KB of code
# Groq payload has size limits, so be conservative: 4000 tokens ≈ 16KB per file
MAX_FILE_TOKENS = int(os.getenv("CAT_MAX_FILE_TOKENS", "4000"))  # ~16KB of code per file
MAX_TOTAL_TOKENS = int(os.getenv("CAT_MAX_TOTAL_TOKENS", "12000"))  # ~48KB total, leaves room for system prompt

def estimate_tokens(text: str) -> int:
    """Rough token estimation: count words and divide characters by 4.
    More accurate than file size for LLM context limits.
    """
    words = len(text.split())
    chars = len(text)
    # Use the higher estimate to be conservative
    return max(words, chars // 4)

# Language targeting: only review code files with these extensions
# Users can override via CAT_REVIEW_EXTENSIONS env (comma-separated, e.g. "py,js,ts")
DEFAULT_REVIEW_EXTENSIONS = [
    'py', 'js', 'ts', 'tsx', 'jsx', 'java', 'c', 'cpp', 'cc', 'h', 'hpp',
    'cs', 'go', 'rs', 'rb', 'php', 'swift', 'kt', 'scala', 'sh', 'bash',
    'yaml', 'yml', 'json', 'xml', 'sql', 'r', 'dart', 'vue', 'svelte'
]
REVIEW_EXTENSIONS = os.getenv("CAT_REVIEW_EXTENSIONS", "").split(",") if os.getenv("CAT_REVIEW_EXTENSIONS") else DEFAULT_REVIEW_EXTENSIONS
REVIEW_EXTENSIONS = [ext.strip().lower() for ext in REVIEW_EXTENSIONS if ext.strip()]

# Bypass mechanism:
# 1. Toggle off in extension UI (removes .vscode/.llm-precommit-enabled marker)
# 2. Use `git commit --no-verify` to skip all Git hooks including this one
# ---------------------

def post_code_review(payload: dict) -> Tuple[bool, Optional[requests.Response], Optional[str]]:
    """Try preferred endpoints in order; return first successful response.

    Returns (ok, response, error_message)
    """
    last_err = None
    last_resp: Optional[requests.Response] = None
    for url in PREFERRED_ENDPOINTS:
        try:
            # Shorter connect timeout for server-first; overall 45s as before
            resp = requests.post(url, json=payload, timeout=(5, 45))
            # Consider HTTP 200 as success; propagate others
            if resp.status_code == 200:
                return True, resp, None
            last_err = f"{url} returned {resp.status_code}: {resp.text[:200]}"
            last_resp = resp
        except requests.exceptions.Timeout:
            last_err = f"Timeout when calling {url}"
        except requests.exceptions.ConnectionError:
            last_err = f"Connection failed for {url}"
        except Exception as e:
            last_err = f"Unexpected error for {url}: {e}"
    return False, last_resp, last_err

def send_file_to_api(file_path: str) -> List[str]:
    """Reads the staged file content and sends it to the Flask API endpoint."""
    try:
        # Get the staged content of the file
        # Explicitly decode as UTF-8 to avoid Windows cp1252 decode errors
        result = subprocess.run(
            ['git', 'show', f':{file_path}'],
            capture_output=True, text=True, encoding='utf-8', errors='ignore', check=True
        )
        code_content = result.stdout

        # Fallback: if staged blob decoding resulted in empty string, try working tree content
        if not code_content.strip() and os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    code_content = f.read()
            except Exception:
                pass
        
        # We must use 'git show' to get the staged content, 
        # not open() which only reads the working directory content.
        
    except subprocess.CalledProcessError as e:
        return [f"ERROR: Could not read staged file content for {file_path}. ({e})"]

    try:
        payload = {"code": code_content, "path": file_path}

        def is_rate_limited(resp: Optional[requests.Response], err_text: Optional[str]) -> bool:
            txt = (resp.text if resp is not None and resp.text else "")[:500].lower()
            status = resp.status_code if resp is not None else None
            if status in (429, 503) and ("rate limit" in txt or "429" in txt):
                return True
            if err_text:
                et = err_text.lower()
                if "429" in et or "rate limit" in et:
                    return True
            return False

        ok, response, err = post_code_review(payload)
        # Handle rate-limit with bounded retry/backoff and write IN_PROGRESS updates
        if not ok and (response is not None or err is not None) and is_rate_limited(response, err):
            max_wait_total = int(os.getenv("CAT_MAX_RATE_LIMIT_WAIT", "60"))
            attempt = 1
            slept_total = 0
            backoff = 5
            while slept_total < max_wait_total:
                # Respect Retry-After if present
                delay = None
                if response is not None:
                    ra = response.headers.get("Retry-After")
                    if ra and ra.isdigit():
                        delay = int(ra)
                if delay is None:
                    delay = min(backoff, max_wait_total - slept_total)
                # Write progress update for UI
                write_results_to_file(
                    "IN_PROGRESS",
                    f"Pre-commit LLM check is rate-limited; retrying in {delay}s (attempt {attempt}).",
                )
                time.sleep(delay)
                slept_total += delay
                backoff = min(backoff * 2, 20)
                attempt += 1
                ok, response, err = post_code_review(payload)
                if ok:
                    break
                # If it's no longer a rate-limit error, stop retrying
                if not is_rate_limited(response, err):
                    break

        if not ok:
            # Differentiate between unreachable backend and reachable-but-error cases
            print("\nPre-commit LLM review request failed.")
            if err:
                print(err)
            if response is None:
                # No HTTP response at all: treat as critical failure (block commit)
                print("Ensure a backend is reachable (server or local 'app.py').")
                return ["CRITICAL HOOK FAILURE: Code review backend is not reachable."]
            # If still rate-limited after retries, block commit with explicit message
            if response.status_code in (429, 503) and ("rate limit" in (response.text or "").lower()):
                return ["CRITICAL HOOK FAILURE: LLM rate limit persists after waiting. Please retry commit shortly or use --no-verify."]
            # Other non-200 response: surface as backend error (treated as warning by main)
            return [f"Backend error {response.status_code}: {response.text[:200]}"]

        result = response.json()
        if result.get("status") == "FAILED":
            return result.get("issues", ["Unspecified review failure"])  # issues list

        return []  # Empty list if OK

    except Exception as e:
        return [f"Unexpected error when processing {file_path}: {str(e)}"]


def should_review_file(file_path: str) -> Tuple[bool, str, int]:
    """Check if file should be reviewed based on extension and token count.
    
    Returns (should_review, reason_if_skipped, token_count)
    """
    # Check extension
    ext = os.path.splitext(file_path)[1].lstrip('.').lower()
    if ext and ext not in REVIEW_EXTENSIONS:
        return False, f"Extension .{ext} not in review list", 0
    if not ext:
        return False, "No extension (binary or special file)", 0
    
    # Check file content size (read staged content and count tokens)
    try:
        # Read staged content using git show
        result = subprocess.run(
            ['git', 'show', f':{file_path}'],
            capture_output=True, text=True, encoding='utf-8', errors='ignore', check=False
        )
        content = result.stdout
        
        # Fallback to working tree if staged read fails
        if not content.strip() and os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
            except Exception:
                return False, "Could not read file content", 0
        
        if not content.strip():
            return False, "File is empty", 0
            
        token_count = estimate_tokens(content)
        if token_count > MAX_FILE_TOKENS:
            return False, f"File too large ({token_count} tokens > {MAX_FILE_TOKENS} limit)", token_count
    except Exception as e:
        return False, f"Could not read file: {e}", 0
    
    return True, "", token_count


def write_results_to_file(status: str, message: str, issues: List[str] = None, warnings: List[str] = None) -> None:
    """Write pre-commit results to JSON file for VS Code extension to read."""
    try:
        # Try to get git root from environment variable (set by hook), fall back to git command
        git_root = os.getenv("CAT_GIT_ROOT")
        if not git_root:
            try:
                git_root = subprocess.run(
                    ['git', 'rev-parse', '--show-toplevel'],
                    capture_output=True, text=True, check=True, cwd=os.getcwd()
                ).stdout.strip()
            except (subprocess.CalledProcessError, FileNotFoundError) as e:
                print(f"[ERROR] Could not determine git root: {e}", file=sys.stderr)
                return
        
        if not git_root:
            print(f"[ERROR] CAT_GIT_ROOT environment variable not set and git command failed", file=sys.stderr)
            return
        
        results_file = os.path.join(git_root, '.vscode', 'precommit-results.json')
        os.makedirs(os.path.dirname(results_file), exist_ok=True)
        
        results = {
            "status": status,
            "message": message,
            "issues": issues or [],
            "warnings": warnings or []
        }
        
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
    except Exception as e:
        # Log but don't block commit if we can't write results file
        print(f"[WARNING] Could not write results file: {e}", file=sys.stderr)

def main() -> int:
    # sys.argv[1:] contains the list of staged files because pass_filenames: true is set
    staged_files = sys.argv[1:]
    
    # Filter files by extension and token count
    files_to_review = []
    skipped_files = []
    total_tokens = 0
    warnings_list = []
    
    for file_path in staged_files:
        should_review, skip_reason, token_count = should_review_file(file_path)
        if should_review:
            total_tokens += token_count
            files_to_review.append(file_path)
        else:
            skipped_files.append((file_path, skip_reason))
    
    # Log skipped files as warning
    if skipped_files:
        skip_msg = f"Skipped {len(skipped_files)} file(s): " + ", ".join([f"{fp} ({reason})" for fp, reason in skipped_files[:3]])
        if len(skipped_files) > 3:
            skip_msg += f" ... and {len(skipped_files) - 3} more"
        warnings_list.append(skip_msg)
    
    if not files_to_review:
        write_results_to_file("OK", "No code files to review", warnings=warnings_list)
        return 0

    # Warn if total context is very large
    if total_tokens > MAX_TOTAL_TOKENS:
        warn_msg = f"⚠️ Total staged code (~{total_tokens} tokens) exceeds limit ({MAX_TOTAL_TOKENS}). Review may be incomplete."
        warnings_list.append(warn_msg)

    all_issues = []
    
    for file_path in files_to_review:
        issues = send_file_to_api(file_path) 
        
        if issues and "CRITICAL HOOK FAILURE" in issues[0]:
            # Distinguish rate-limit exhaustion vs unreachable backend
            if "rate limit" in issues[0].lower():
                write_results_to_file("FAILED", "LLM rate limit: pre-commit check did not complete", [issues[0]], warnings_list)
            else:
                write_results_to_file("FAILED", "Backend unavailable", ["CRITICAL: Code review backend is not reachable"], warnings_list)
            return 1
        # Treat explicit backend HTTP errors (e.g., 429/503) as warnings, not blockers
        if issues and issues[0].startswith("Backend error "):
            warnings_list.append(issues[0])
            continue
        if issues:
            all_issues.extend(issues)
    
    if all_issues:
        write_results_to_file("FAILED", f"Found {len(all_issues)} critical issue(s)", all_issues, warnings_list)
        return 1
    else:
        write_results_to_file("OK", "No critical issues found", warnings=warnings_list)
        return 0

if __name__ == "__main__":
    sys.exit(main())
