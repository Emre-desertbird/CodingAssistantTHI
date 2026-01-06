# thiCodingAssistant

AI-powered coding assistant for Visual Studio Code that helps you write better code through intelligent chat, code review, and automated suggestions.

## 🚀 Quick Start

**Full Stack**: `start-dev.bat` - Backend + Extension  
**Extension Only**: `start-extension.bat` - Just the extension

Prerequisite (when using THI infrastructure): Connect to the THI VPN if you want to use the deployed backend and models provided by THI. If you run your own backend and use a personal Groq API key, the VPN is not required. VPN info: https://www.thi.de/service/it-service/vpn/

### First-Time Setup

```bash
# 1. Install dependencies
npm run install:all

# 2. Setup API key (for Groq fallback)
# The script will prompt you if password.env is missing
# OR manually create backend/password.env:
#   GROQ_API_KEY=your_api_key_here

# 3. Start
.\start-dev.bat
```

**Get API Key**: Free at [console.groq.com](https://console.groq.com/)

## 📁 Structure

```
thiCodingAssistant/
├── start-dev.bat       # Full stack launcher
├── start-extension.bat # Extension only
├── backend/            # Flask server (configurable port, default: 3000)
└── extension/          # VS Code extension
```

### Extension Structure

**Core Components** (`extension/src/`):
- `extension.ts` - Entry point, registers webview provider and commands
- `bus.ts` - Message bus between extension and webview, pre-commit hook management
- `view.ts` - Webview provider that loads the Vue UI, manages webview lifecycle
- `config.ts` - Centralized backend URLs (server + local)

**Webview UI** (`extension/webview/src/`):
- `ChatPanel.vue` - Main chat and mode selection UI (chat, suggestions, code-summary)
- `main.ts` - Webview entry point, renders ChatPanel
- `styles.css` - UI styling

**Resources**:
- `extension/resources/assistantIcon.svg` - Sidebar icon with currentColor support
- `extension/resources/icon.png` - Extension marketplace icon
- Dummy demo repository (for testing Code Summary / Suggestions / Pre-commit):https://github.com/gollrokh/CAT-Dummy-Repository.git

## 💻 Commands

```bash
start-dev.bat              # Full stack
start-extension.bat        # Extension only
npm run extension:compile  # Build extension
```

**VS Code**: Press **F5** → Select "Extension with Backend"  
**Backend Separately**: `cd backend && py app.py`

## ⚙️ Configuration

**API Keys** (required for Groq fallback):

Create `backend/password.env`:
```env
GROQ_API_KEY=your_api_key_here
```

**Port Configuration** (optional):

Copy `config.env.template` to `config.env` and customize:
```env
PORT=3000                    # Backend server port
SERVER_BACKEND_PORT=30016    # Server backend NodePort
```

The startup scripts automatically load `config.env` if it exists.

**Backend URLs**: Configured in `extension/src/config.ts`
- `SERVER_BACKEND` - Production backend (defaults to http://10.10.240.8:30016)
- `LOCAL_BACKEND` - Local development backend (defaults to http://127.0.0.1:3000)

## 🔧 Troubleshooting

| Issue | Fix |
|-------|-----|
| Backend fails | `cd backend && .\venv\Scripts\pip install -r requirements.txt` |
| Extension not loading | `npm run extension:compile` |
| Port conflict | Copy `config.env.template` to `config.env` and set `PORT=8080` |

## 📖 Usage

1. **Chat**: Open sidebar, chat with AI
2. **Code summary**: toggle this feature, select code to be reviewed, send to confirm
3. **Code improvement suggestions**: toggle this feature, select code to be improved, send to confirm
4. **Pre-commit check**: Click "Enable" in extension → commits auto-reviewed (enabled by default, can be disabled)

## License

MIT
