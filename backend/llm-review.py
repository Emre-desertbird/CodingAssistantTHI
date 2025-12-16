import sys
import os
import subprocess
import requests
import json
from typing import List, Tuple, Optional

# --- Configuration ---
# Preferred endpoints (server-first, then local). You can override via env vars.
SERVER_BACKEND = os.getenv("CAT_SERVER_BACKEND", "http://10.10.240.8:30015")
LOCAL_BACKEND = os.getenv("CAT_LOCAL_BACKEND", "http://127.0.0.1:3000")
PREFERRED_ENDPOINTS = [f"{SERVER_BACKEND}/code-review", f"{LOCAL_BACKEND}/code-review"]

# Token/word limits to avoid overwhelming LLM context windows
# Rough estimate: 1 token ≈ 4 characters, so 4000 tokens ≈ 16KB of code
MAX_FILE_TOKENS = int(os.getenv("CAT_MAX_FILE_TOKENS", "8000"))  # ~32KB of code per file
MAX_TOTAL_TOKENS = int(os.getenv("CAT_MAX_TOTAL_TOKENS", "30000"))  # ~120KB total, leaves room for system prompt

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
    for url in PREFERRED_ENDPOINTS:
        try:
            # Shorter connect timeout for server-first; overall 45s as before
            resp = requests.post(url, json=payload, timeout=(5, 45))
            # Consider HTTP 200 as success; propagate others
            if resp.status_code == 200:
                return True, resp, None
            last_err = f"{url} returned {resp.status_code}: {resp.text[:200]}"
        except requests.exceptions.Timeout:
            last_err = f"Timeout when calling {url}"
        except requests.exceptions.ConnectionError:
            last_err = f"Connection failed for {url}"
        except Exception as e:
            last_err = f"Unexpected error for {url}: {e}"
    return False, None, last_err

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

        ok, response, err = post_code_review(payload)
        if not ok or response is None:
            # Differentiate between unreachable backend and reachable-but-error cases
            print("\nPre-commit LLM review request failed.")
            if err:
                print(err)
            # Treat as a critical hook failure only when the backend is unreachable
            if response is None:
                print("Ensure a backend is reachable (server or local 'app.py').")
                return ["CRITICAL HOOK FAILURE: Code review backend is not reachable."]
            # If we got a non-200 response, surface it as a normal issue to block the commit with details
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
    
    # Check file content size (read and count tokens)
    try:
        if not os.path.exists(file_path):
            return False, "File does not exist", 0
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        token_count = estimate_tokens(content)
        if token_count > MAX_FILE_TOKENS:
            return False, f"File too large ({token_count} tokens > {MAX_FILE_TOKENS} limit)", token_count
    except Exception as e:
        return False, f"Could not read file: {e}", 0
    
    return True, "", token_count


def write_results_to_file(status: str, message: str, issues: List[str] = None, warnings: List[str] = None) -> None:
    """Write pre-commit results to JSON file for VS Code extension to read."""
    try:
        git_root = subprocess.run(
            ['git', 'rev-parse', '--show-toplevel'],
            capture_output=True, text=True, check=True
        ).stdout.strip()
        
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
    except Exception as e:
        # Silently fail - don't block commit if we can't write results file
        pass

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
            # If the server is down, write error and block commit
            write_results_to_file("FAILED", "Backend unavailable", ["CRITICAL: Code review backend is not reachable"], warnings_list)
            return 1
        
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
