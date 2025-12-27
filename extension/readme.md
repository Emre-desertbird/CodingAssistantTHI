# THI Coding Assistant

AI-powered coding assistant for THI projects — chat with your backend models, get code suggestions, and generate clear summaries directly inside VS Code.

## What it does

THI Coding Assistant adds a dedicated **CAT** view in the Activity Bar. From there you can:

- **Chat** with an AI backend in a side panel
- **Get Suggestions** for selected code (improvements, refactors, best practices)
- **Generate Code Summary** for selected code (high-level explanation + key logic)
- **Manual Review** of the active file (actionable feedback / potential fixes)
- **Pre-commit Hook Toggle** (enable/disable a managed hook from the extension)
- **Backend Auto-Discovery** (prefers server backend, falls back to local)

## Quick Start

1. Install the extension.
2. Open the **CAT** icon in the Activity Bar.
3. Make sure your backend is reachable:
   - Server backend (preferred)
   - Local backend (fallback)

> If the backend is not reachable, the extension UI may still load, but actions that require model calls will fail.

## Configuration

Backend URLs are defined in **`src/config.ts`**:

- `SERVER_BACKEND` — production / remote backend
- `LOCAL_BACKEND` — local development backend

## Development

From the repository root:

```bash
# Build webview + compile extension
cd extension
npm run build

# Launch extension in a debug window
code --extensionDevelopmentPath=$(pwd)

