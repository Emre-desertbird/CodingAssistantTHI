### THI Coding Assistant (CAT) Backend

Flask backend that connects to Ollama and Groq for chat and code review.
Now modular: hook script is served from a dedicated blueprint (`hooks.py`).

---
# File Structure
- app.py              — Flask app entry; registers blueprints and endpoints
- hooks.py            — Blueprint providing `GET /get-hook-script` (pre-commit script)
- chat_history.py     — Utilities for session history formatting
- test_request.py     — Simple test client for chat
- requirements.txt    — Python dependencies
- password.env        — Secrets (e.g., `GROQ_API_KEY`)

### Develop (local)
From the repository root, the backend lives in `backend/`.

1) Create + activate virtual environment
```
cd backend
python -m venv venv
venv\Scripts\activate   # Windows
# or
source venv/bin/activate # Linux/macOS
```

2) Configure secrets
Create `password.env` with at least:
```
GROQ_API_KEY=your_groq_api_key_here
```

3) Install dependencies
```
pip install -r requirements.txt
```

4) Run the backend server (dev)
```
python app.py
```

5) Smoke test
```
python test_request.py
```

### Pre-Commit Hook (managed)
- The VS Code extension installs the hook by fetching `GET /get-hook-script`.
- The script:
	- Reads repo `cat.precommit-enabled` from `.git/config`.
	- Reviews staged files by POSTing to `/code-review` (server-first, then local fallback).
	- Allows commits if backend is unreachable or when disabled.
	- Blocks only if backend returns `status: "FAILED"` for a file.

### Endpoints
- POST `/chat` — Chat with Ollama-first, Groq fallback.
- POST `/code-review` — Pre-commit code review for critical issues only.
- POST `/review-selection` — Manual file review with structured fixes.
- GET `/health` — Health check.
- GET `/get-hook-script` — Returns the managed pre-commit shell script.

### Windows Quickstart
```
cd backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py app.py
```