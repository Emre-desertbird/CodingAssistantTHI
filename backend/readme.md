### THI Coding Assistant (CAT) Backend

A simple Flask backend that connects to Ollama and Groq APIs for code review and chat completions.
Includes token-based context limits and language-targeted file filtering.

---
# File Structure
app.py              # Flask server with chat and code review endpoints
llm-review.py       # Pre-commit hook script that reviews staged files
test_request.py     # Simple test client to send a message
requirements.txt    # Python dependencies
password.env        # Contains your GROQ_API_KEY

### Develop
From the repository root, the backend lives in the `backend/` folder.
 
1) Create + activate virtual environment
```
cd backend
python -m venv venv
venv\Scripts\activate (on Windows)
source venv/bin/activate (on Linux/macOS)
```

2) Create a password.env file in the same directory:
```
GROQ_API_KEY=your_groq_api_key_here
```

3) Install deps
```
pip install -r requirements.txt
```

4) Run the backend server
```
python app.py
```

5) Test the Endpoint
```
python test_request.py
```

### Pre-Commit Hook
The `llm-review.py` script runs automatically when you commit code (if enabled in the extension):
- **Filters**: Only reviews code files (.py, .js, .ts, .java, .go, .rb, .php, etc.)
- **Skips**: Binaries, assets, files larger than token limit
- **Blocks**: Commits with critical issues (security, logic errors, dangerous practices)
- **Results**: Writes to `.vscode/precommit-results.json` for VS Code extension to display in chat

### Endpoints

#### POST /chat
General chat endpoint with Ollama-first, Groq-fallback strategy.

#### POST /code-review
Pre-commit hook endpoint - reviews staged files for critical issues only.

#### POST /review-selection
Manual code review endpoint (triggered by "Review Code" button in extension).

#### GET /health
Health check for both Ollama and Groq backends.

Quickstart: Backend for Windows
```
cd backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py app.py
```