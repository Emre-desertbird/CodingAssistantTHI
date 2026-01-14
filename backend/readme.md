# Backend Structure

## API Endpoints

### Core Endpoints (`controller.py`)
- `POST /chat` - Chat completion with model auto-selection
- `POST /code-review` - Pre-commit hook validation (critical issues only)
- `POST /review-selection` - Manual file review with structured fixes
- `GET /models` - List available models from Ollama
- `GET /ollama/status` - Backend health and model availability
- `GET /health` - Kubernetes health probe
- `GET /get-hook-script` - Generate pre-commit hook script

## Service Layer (`service.py`)

### Main Functions
- **`process_chat()`** - Handles chat requests with session history context
- **`process_code_review()`** - Pre-commit validation (syntax, security, logic errors)
- **`process_review_selection()`** - Manual file review with line-by-line fixes
- **`select_best_model()`** - Automatic model selection based on feature type and availability
- **`model_matches_priority()`** - Flexible model name matching (handles version tags and name variations)

### LLM Backends
- **Primary**: Ollama cluster (server deployment)
- **Fallback**: Groq API (when Ollama unavailable)

Both backends use `call_ollama()` and `call_groq()` functions with consistent interfaces.

## Configuration Files

- `password.env` - API keys (gitignored, required for Groq fallback)
- `models.json` - Model priority rankings for auto-selection by feature type
- `requirements.txt` - Python dependencies

## Deployment

- `Dockerfile` - Container image
- `backend-deployment.yaml` - Kubernetes deployment
- `backend-service.yaml` - Kubernetes service

## Running Locally

See [main README](../README.md) for setup and launch instructions.
