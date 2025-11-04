### thi-coding-assistant (Demo Repository)
A functional demo repo with a basic project structure.
A smart pre-commit hook that simulates LLM-powered code review for Python and JavaScript.

### Quick Start (copy-paste order)

## Install the hook

# Windows
copy llm-pre-commit-demo\pre-commit.py .git\hooks\pre-commit

## Test the hook
git add .
git commit -m "Test commit"

# Hook runs automatically and reviews your code

## (Optional) Skip hook if needed
git commit --no-verify -m "Emergency fix"