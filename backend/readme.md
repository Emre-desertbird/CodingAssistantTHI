# Backend Structure

## Core Components

- **`app.py`** - Main Flask server with API endpoints
  - `/chat` - Chat with AI (Ollama or Groq)
  - `/code-review` - Code review endpoint for pre-commit hooks
  - `/health` - Health check

- **`hooks.py`** - Blueprint that generates the pre-commit hook script
  - `GET /get-hook-script` - Returns POSIX shell script with backend URL embedded

- **`chat_history.py`** - Utilities for session history formatting

- **`check_api_key.py`** - API key setup helper (prompts for key if missing)

## Configuration

- `password.env` - Your API keys (gitignored)
- `requirements.txt` - Python dependencies

## Deployment

- `Dockerfile` - Container image
- `backend-deployment.yaml` - Kubernetes deployment
- `backend-service.yaml` - Kubernetes service

## Running Locally

See [main README](../README.md) for setup and launch instructions.
