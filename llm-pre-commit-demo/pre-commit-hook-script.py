#!/usr/bin/env py
"""
Demo pre-commit hook that simulates LLM code review.
"""

import subprocess
import sys
import os

def get_staged_changes():
    """Get the list of staged files."""
    try:
        result = subprocess.run(
            ['git', 'diff', '--cached', '--name-only'],
            capture_output=True, text=True, check=True
        )
        changed_files = result.stdout.strip().split('\n')
        return [f for f in changed_files if f]
    except subprocess.CalledProcessError as e:
        print(f"Error getting staged changes: {e}")
        return []

def get_file_extension(file_path):
    """Get file extension for language-specific checks."""
    return os.path.splitext(file_path)[1].lower()

def simulate_llm_review(file_path):
    """Simulate basic static code review checks."""
    issues = []
    file_ext = get_file_extension(file_path)

    # Ignore binary files
    if file_ext in ['.pyc', '.bin', '.exe', '.dll']:
        return issues

    try:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
            lines = content.split('\n')

            for i, line in enumerate(lines, 1):
                line_clean = line.strip()

                # Universal checks (all languages)
                if 'TODO' in line:
                    issues.append(f"Line {i}: TODO comment found")
                if 'password' in line.lower() and '=' in line:
                    issues.append(f"Line {i}: Possible hardcoded password")

                # Python-specific checks
                if file_ext == '.py':
                    if 'print(' in line and 'debug' not in file_path.lower():
                        issues.append(f"Line {i}: print statement detected, use logging instead")
                    if 'except:' in line and 'except Exception:' not in line:
                        issues.append(f"Line {i}: Bare except clause, specify exception")
                    if 'x,y' in line and 'def ' in line:
                        issues.append(f"Line {i}: Missing space in parameters (should be 'x, y')")
                    if 'x>y' in line or 'x < y' in line.replace(' ', ''):
                        issues.append(f"Line {i}: Missing spaces around operator")
                    if 'temp = ' in line and line_clean.startswith('temp ='):
                        issues.append(f"Line {i}: Possibly unused variable 'temp'")
                    if 'for i in range(len(' in line and ')):' in line:
                        issues.append(f"Line {i}: Inefficient loop (use for item in data)")
                    if 'def ' in line and '):' in line and '->' not in line:
                        if 'poorly_written_function' in line or 'another_function' in line:
                            issues.append(f"Line {i}: Missing return type hint")

                # JavaScript-specific checks
                elif file_ext == '.js':
                    if 'console.log' in line:
                        issues.append(f"Line {i}: console.log detected, remove for production")
                    if 'function(' in line and ') {' in line and line.count(',') > 0:
                        # Check for missing spaces in function parameters
                        if 'function(' in line.replace(' ', ''):
                            issues.append(f"Line {i}: Missing space after 'function'")
                    if 'for(let i=0;' in line.replace(' ', ''):
                        issues.append(f"Line {i}: Consider using for...of loop instead")
                    if 'function unused' in line or 'unusedHelper' in line:
                        issues.append(f"Line {i}: Unused function detected")
                    if 'if(a>b)' in line.replace(' ', ''):
                        issues.append(f"Line {i}: Missing spaces around operator")

    except Exception as e:
        issues.append(f"Could not read file (skipped): {file_path} ({e})")

    return issues

def main():
    print("LLM Pre-commit Review Starting...")
    print("=" * 50)

    staged_files = get_staged_changes()

    if not staged_files:
        print("No staged files.")
        return 0

    print(f"Reviewing {len(staged_files)} staged file(s):")
    for file in staged_files:
        print(f"  - {file}")

    print("=" * 50)

    total_issues = 0
    for file_path in staged_files:
        if not os.path.exists(file_path):
            continue

        issues = simulate_llm_review(file_path)

        if issues:
            print(f"\nFILE: {file_path}")
            for issue in issues:
                print(f"  ISSUE: {issue}")
                total_issues += 1

    print("=" * 50)

    if total_issues > 0:
        print(f"Found {total_issues} issue(s)")
        print("Fix them before committing or bypass with:")
        print("  git commit --no-verify")
        return 1
    else:
        print("No issues found. Ready to commit.")
        return 0

if __name__ == "__main__":
    sys.exit(main())