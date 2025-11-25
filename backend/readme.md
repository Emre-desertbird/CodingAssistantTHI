# THI Coding Assistant (CAT) Backend

A FastAPI backend implementing the **Model Context Protocol (MCP)** architecture for modular, extensible tool integration. Connects to Groq API and other external services through a unified protocol.

---

## Architecture

The backend follows the MCP layered architecture:

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃  Host Application (FastAPI)    ┃  ← app.py
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃         MCP Client             ┃  ← mcp_client.py
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃         MCP Server             ┃  ← mcp_server.py
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃     External Data/Tools        ┃  ← tools/*.py
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
```

| Layer | Responsibility |
|-------|---------------|
| **Host** | User-facing FastAPI endpoints |
| **Client** | JSON-RPC messaging protocol |
| **Server** | Tool registry and routing |
| **Tools** | External API integrations |
---

## File Structure

```
backend/
├── app.py                  # Host Application - FastAPI endpoints
├── mcp_client.py           # MCP Client - Messenger layer
├── mcp_server.py           # MCP Server - Tool registry & routing
├── tools/
│   ├── __init__.py         # Package marker
│   ├── groq_tool.py        # Groq LLM API integration
│   ├── file_tool.py        # Local filesystem operations
│   ├── web_tool.py         # HTTP/Web requests
│   └── github_tool.py      # GitHub API integration
├── test_backend.py         # Comprehensive test suite (17 tests)
├── test_request.py         # Interactive test client
├── requirements.txt        # Python dependencies
└── password.env            # API keys (not in git)
```

---

## Available Tools

| Tool               | Description                   |
|--------------------|-------------------------------|
| `groq_chat`        | Send messages to Groq LLM API |
| `groq_health`      | Check Groq API health status  |
| `groq_suggestion`  | Request LLM code suggestions  |
| `file_read`        | Read content from local files |
| `file_write`       | Write content to local files  |
| `list_directory`   | List files in a directory     |
| `web_fetch`        | Fetch content from URLs       |
| `github_repos`     | List GitHub repositories      |
| `github_repo_info` | Get repository details        |

---

## API Endpoints

| Method | Endpoint        | Description                   |
|--------|-----------------|-------------------------------|
| `POST` | `/chat`         | Send chat message through MCP |
| `POST` | `/suggestion`   | Request LLM code suggestions  |
| `GET`  | `/tools`        | List all available tools      |
| `POST` | `/tools/<name>` | Execute a specific tool       |
| `GET`  | `/health`       | Health check endpoint         |

**Example Request:**
```bash
# Chat endpoint
curl -X POST http://localhost:3000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello, how are you?"}'

# Response format
{
  "content": {
    "response": "I'm doing well, thank you!"
  }
}
```

```bash
# Suggestion endpoint
curl -X POST http://localhost:3000/suggestion \
  -H "Content-Type: application/json" \
  -d '{
        "task": "improve",
        "code": "bad_code = 1"
      }'

# Response format
{
  "content": {
    "suggestion": "Refactored code...",
    "task": "improve",
    "model": "llama-3.1-8b-instant"
  }
}
```

---

## Development Setup

From the repository root, the backend lives in the `backend/` folder.

### 1. Create & activate virtual environment
```bash
cd backend
python -m venv venv

venv\Scripts\activate (on Windows)
source venv/bin/activate (on Linux/macOS)
```

### 2. Create password.env file
```env
GROQ_API_KEY=your_groq_api_key_here
GITHUB_TOKEN=your_github_token_here  # optional
GROQ_MODEL=qwen/qwen3-32b            # optional, default model
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Create tools directory structure
```bash
mkdir -p tools
touch tools/__init__.py
```

### 5. Run the backend server
```bash
python app.py
```

Server runs at `http://localhost:3000` with auto-reload enabled.

---

## Testing

### Run comprehensive test suite
```bash
python test_backend.py
```

### Test the API manually
```bash
# Run all predefined tests
python test_request.py

# Interactive mode
python test_request.py -i
```

**Interactive Commands:**
```
> chat Hello, how are you?
> suggest improve "def add(a,b): return a+b"
> tools
> exec groq_health {}
> exec list_directory {"path": "."}
> health
> quit
```

### Test specific endpoints via curl
```bash
# Health check
curl http://localhost:3000/health

# List available tools
curl http://localhost:3000/tools

# Send chat message
curl -X POST http://localhost:3000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What tools do you have?"}'

# Request Suggestions
  curl -X POST http://localhost:3000/suggestion \
  -H "Content-Type: application/json" \
  -d '{
        "task": "improve",
        "code": "bad_code = 1"
      }'

# Execute a tool directly
curl -X POST http://localhost:3000/tools/groq_health \
  -H "Content-Type: application/json" \
  -d '{}'
```

---

## Adding New Tools

### 1. Create a new tool file in `tools/`
```python
# tools/my_tool.py
import os
from typing import Dict

class MyTool:
    """Description of what this tool does."""
    
    def __init__(self):
        self.api_key = os.getenv("MY_API_KEY")
    
    def my_action(self, param: str) -> Dict:
        """
        Perform an action.
        
        Args:
            param: Input parameter
            
        Returns:
            Dict with result
        """
        try:
            # Your implementation here
            result = f"Processed: {param}"
            return {"result": result}
        except Exception as e:
            return {"error": str(e)}
```

### 2. Register the tool in `mcp_server.py`
```python
# In _register_tools() method
from tools.my_tool import MyTool

my_tool = MyTool()
self._register_tool(
    name="my_action",
    description="Description of what this tool does",
    input_schema={
        "type": "object",
        "properties": {
            "param": {
                "type": "string",
                "description": "Input parameter description"
            }
        },
        "required": ["param"]
    },
    handler=my_tool.my_action
)
```

### 3. Test your new tool
```bash
curl -X POST http://localhost:3000/tools/my_action \
  -H "Content-Type: application/json" \
  -d '{"param": "test value"}'
```

---

## Request Flow

```
User Request (Frontend/Client)
         ↓
┌─────────────────┐
│     app.py      │  POST /chat → FastAPI endpoint
└────────┬────────┘
         ↓
┌─────────────────┐
│  mcp_client.py  │  send_chat_request() → JSON-RPC formatting
└────────┬────────┘
         ↓
┌─────────────────┐
│  mcp_server.py  │  handle_request() → Route to tool
└────────┬────────┘
         ↓
┌─────────────────┐
│  groq_tool.py   │  chat() → Execute API call
└────────┬────────┘
         ↓
    Groq API (External)
         ↓
   ← Response flows back through each layer ←
```