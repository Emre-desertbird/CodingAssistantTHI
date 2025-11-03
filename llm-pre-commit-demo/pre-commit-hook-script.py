"""
Demo pre-commit hook that simulates LLM code review.
This would be replaced with actual LLM integration.
"""

import subprocess
import sys
import os

def get_staged_changes():
    """Get the diff of staged changes."""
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

def simulate_llm_review(file_path):
    """
    Simulate LLM code review with basic pattern matching.
    """
    issues = []
    
    try:
        with open(file_path, 'r') as f:
            content = f.read()
            lines = content.split('\n')
            
            # Basic pattern matching for demo purposes
            for i, line in enumerate(lines, 1):
                line_clean = line.strip()
                
                # Check for common issues
                if 'TODO' in line:
                    issues.append(f"Line {i}: TODO comment found - consider addressing before commit")
                if 'print(' in line and 'debug' not in file_path.lower():
                    issues.append(f"Line {i}: print statement detected - consider using proper logging")
                if 'except:' in line and 'except Exception:' not in line:
                    issues.append(f"Line {i}: Bare except clause - specify exception types")
                if 'password' in line.lower() and '=' in line:
                    issues.append(f"Line {i}: Potential hardcoded credential")
                
                # NEW: Additional patterns for the demo issues
                if 'x,y' in line and 'def ' in line:
                    issues.append(f"Line {i}: Missing space in parameters - should be 'x, y'")
                if 'x>y' in line or 'x < y' in line.replace(' ', ''):
                    issues.append(f"Line {i}: Missing spaces around operator - should be 'x > y'")
                if 'temp = ' in line and line_clean.startswith('temp ='):
                    # Simple check for unused variables (basic demo version)
                    issues.append(f"Line {i}: Potentially unused variable 'temp'")
                if 'for i in range(len(' in line and ')):' in line:
                    issues.append(f"Line {i}: Inefficient iteration - use for item in data")
                if 'def ' in line and '):' in line and '->' not in line:
                    if 'poorly_written_function' in line or 'another_function' in line:
                        issues.append(f"Line {i}: Missing return type hint")
                    
    except FileNotFoundError:
        issues.append("File not found - may have been deleted")
    
    return issues

def main():
    """Main pre-commit hook logic."""
    print("🔍 LLM Pre-commit Review Starting...")
    print("=" * 50)
    
    staged_files = get_staged_changes()
    
    if not staged_files:
        print("No staged changes to review.")
        return 0
    
    print(f"Reviewing {len(staged_files)} staged file(s):")
    for file in staged_files:
        print(f"  - {file}")
    
    print("\n" + "=" * 50)
    
    total_issues = 0
    for file_path in staged_files:
        if not os.path.exists(file_path):
            continue
            
        issues = simulate_llm_review(file_path)
        if issues:
            print(f"\n📄 {file_path}:")
            for issue in issues:
                print(f"   ⚠️  {issue}")
                total_issues += 1
    
    print("\n" + "=" * 50)
    
    if total_issues > 0:
        print(f"🚨 Found {total_issues} potential issue(s)")
        print("💡 Consider addressing these before committing")
        print("   (To bypass, use: git commit --no-verify)")
        return 1  # Block commit
    else:
        print("✅ No issues found - ready to commit!")
        return 0  # Allow commit


if __name__ == "__main__":
    sys.exit(main())