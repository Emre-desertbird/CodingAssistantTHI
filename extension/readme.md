# Extension Structure

## Core Components

### Extension Core (`src/`)

- **`extension.ts`** - Entry point, registers webview provider and commands
- **`bus.ts`** - Message bus between extension and webview, pre-commit hook management
- **`view.ts`** - Webview provider that loads the Vue UI, manages webview lifecycle
- **`config.ts`** - Centralized backend URLs (server + local)

### Webview UI (`webview/src/`)

- **`ChatPanel.vue`** - Main chat and mode selection UI (chat, suggestions, code-summary)
- **`main.ts`** - Webview entry point, renders ChatPanel
- **`styles.css`** - UI styling

### Resources

- `resources/` - Icons for Activity Bar (assistant-dark.svg)

## Features

- **Chat Mode** - Conversation with AI backend
- **Suggestions** - Code improvement suggestions for selected text
- **Code Summary** - Summary of selected code
- **Manual Review** - Review active file with inline fixes
- **Pre-commit Hook** - Toggle managed git hook in settings
- **Model Auto-Discovery** - Prefers server backend, falls back to local

## Development

From the repository root:

```bash
# Build webview + compile extension
cd extension
npm run build

# Launch extension in debug window
code --extensionDevelopmentPath=$(pwd)

# Or from root
npm run extension:compile
npm run extension:watch  # For live recompilation
```

## Configuration

**Backend URLs**: `src/config.ts`
- `SERVER_BACKEND` - Production backend
- `LOCAL_BACKEND` - Local development backend

See [main README](../README.md) for complete setup instructions.