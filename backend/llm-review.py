import sys
import os
import requests
from typing import List, Tuple

# --- Configuration ---
# The URL of your running Flask service
API_ENDPOINT = "http://127.0.0.1:3000/code-review" 
# ---------------------

def send_file_to_api(file_path: str) -> List[str]:
    """Reads the staged file content and sends it to the Flask API endpoint."""
    try:
        # Get the staged content of the file
        result = subprocess.run(
            ['git', 'show', f':{file_path}'],
            capture_output=True, text=True, check=True
        )
        code_content = result.stdout
        
        # We must use 'git show' to get the staged content, 
        # not open() which only reads the working directory content.
        
    except subprocess.CalledProcessError as e:
        return [f"ERROR: Could not read staged file content for {file_path}. ({e})"]

    try:
        payload = {
            "code": code_content,
            "path": file_path
        }

        # Call the local Flask API
        response = requests.post(API_ENDPOINT, json=payload, timeout=45)
        response.raise_for_status()
        
        result = response.json()
        
        if result.get("status") == "FAILED":
            # Return the list of issues provided by the LLM
            return result["issues"] 
        
        return [] # Empty list if OK

    except requests.exceptions.ConnectionError:
        print(f"\nCRITICAL ERROR: Cannot connect to {API_ENDPOINT}.")
        print("Ensure your Flask server ('app.py') is running on port 3000!")
        return ["CRITICAL HOOK FAILURE: Flask server is not reachable."]

    except Exception as e:
        return [f"Unexpected error when processing {file_path}: {str(e)}"]


def main() -> int:
    # sys.argv[1:] contains the list of staged files because pass_filenames: true is set
    staged_files = sys.argv[1:] 
    
    print("LLM Code Review (via Local API) Starting...")
    print("=" * 50)
    print(f"Reviewing {len(staged_files)} staged file(s)...")

    total_issues = 0
    
    for file_path in staged_files:
        if not os.path.exists(file_path):
            continue
            
        print(f"Checking file: {file_path}")
        
        issues = send_file_to_api(file_path) 
        
        if issues and "CRITICAL HOOK FAILURE" in issues[0]:
            # If the server is down, we must stop the commit immediately
            return 1
        
        if issues:
            print(f"\nFILE: {file_path}")
            for issue in issues:
                print(f"  ISSUE: {issue}")
                total_issues += 1
    
    print("=" * 50)

    if total_issues > 0:
        print(f"Found {total_issues} issue(s). Fix them before committing.")
        return 1
    else:
        print("Review OK. No issues found. Commit allowed.")
        return 0

if __name__ == "__main__":
    # Ensure subprocess is imported for git commands
    import subprocess 
    sys.exit(main())