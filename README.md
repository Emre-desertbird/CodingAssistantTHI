# thiCodingAssistant

AI-powered VS Code extension with pre-commit code review using Ollama and Groq.

## 🚀 Quick Start

**Full Stack**: `start-dev.bat` - Backend + Extension  
**Extension Only**: `start-extension.bat` - Just the extension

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
├── backend/            # Flask server (port 3000)
└── extension/          # VS Code extension
```

## 💻 Commands

```bash
start-dev.bat              # Full stack
start-extension.bat        # Extension only
npm run extension:compile  # Build extension
```

**VS Code**: Press **F5** → Select "Extension with Backend"  
**Backend Separately**: `cd backend && py app.py`

## ⚙️ Configuration

**Groq API Key** (required for code review fallback):

Create `backend/password.env`:
```env
GROQ_API_KEY=your_api_key_here
```

**Backend URLs**: `extension/src/config.ts`

## 🔧 Troubleshooting

| Issue | Fix |
|-------|-----|
| Backend fails | `cd backend && .\venv\Scripts\pip install -r requirements.txt` |
| Extension not loading | `npm run extension:compile` |
| Port conflict | Change port in `backend/app.py` |

## 📖 Usage

1. **Chat**: Open sidebar, chat with AI
2. **Code summary**: toggle this feature, select code to be reviewed, send to confirm
3. **Code improvement suggestions**: toggle this feature, select code to be improved, send to confirm
4. **Pre-commit check**: Click "Enable" in extension → commits auto-reviewed (enabled by default, can be disabled)

## License

MIT
