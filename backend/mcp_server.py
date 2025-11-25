import json
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime

# Import external tool connectors
from tools.groq_tool import GroqTool
from tools.file_tool import FileTool
from tools.web_tool import WebTool
from tools.github_tool import GitHubTool

class MCPServer:
    """
    MCP Server - Central hub for tool management and execution.
    Implements JSON-RPC style protocol for tool communication.
    """
    
    def __init__(self):
        """Initialize server with tool registry."""
        self._tools: Dict[str, Dict] = {}
        self._resources: Dict[str, Callable] = {}
        self._logs: List[Dict] = []
        
        # Register all external tools
        self._register_tools()
        self._register_resources()
    
    def _log(self, level: str, message: str):
        """Internal logging."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message
        }
        self._logs.append(entry)
        if len(self._logs) > 100:
            self._logs.pop(0)
        print(f"[MCP Server] [{level}] {message}")
    
    # ---------------------------------------------------------
    # Tool Registration
    # ---------------------------------------------------------
    
    def _register_tools(self):
        """Register all available external tools."""
        
        # Groq LLM Tool
        groq = GroqTool()
        self._register_tool(
            name="groq_chat",
            description="Send messages to Groq LLM API",
            input_schema={
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Message to send"},
                    "model": {"type": "string", "description": "Model to use"}
                },
                "required": ["message"]
            },
            handler=groq.chat
        )
        
        self._register_tool(
            name="groq_health",
            description="Check if Groq API is healthy and accessible",
            input_schema={
                "type": "object",
                "properties": {}
            },
            handler=groq.health_check
        )
        
        self._register_tool(
            name="groq_suggestion",
            description="Get code suggestions from specialized coding model",
            input_schema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Code snippet to analyze"
                    },
                    "context": {
                        "type": "string",
                        "description": "Optional context about the code"
                    },
                    "task": {
                        "type": "string",
                        "enum": ["improve", "debug", "explain", "complete", "optimize", "refactor"],
                        "description": "Type of suggestion to get"
                    }
                },
                "required": ["code"]
            },
            handler=groq.suggestion
        )
        
        # File Tools
        file_tool = FileTool()
        self._register_tool(
            name="file_read",
            description="Read content from a file",
            input_schema={
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Path to file"}
                },
                "required": ["filepath"]
            },
            handler=file_tool.read
        )
        
        self._register_tool(
            name="file_write",
            description="Write content to a file",
            input_schema={
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "Path to file"},
                    "content": {"type": "string", "description": "Content to write"},
                    "mode": {"type": "string", "enum": ["write", "append"]}
                },
                "required": ["filepath", "content"]
            },
            handler=file_tool.write
        )
        
        self._register_tool(
            name="list_directory",
            description="List files in a directory",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path"}
                }
            },
            handler=file_tool.list_dir
        )
        
        # Web Tool
        web = WebTool()
        self._register_tool(
            name="web_fetch",
            description="Fetch content from a URL",
            input_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to fetch"}
                },
                "required": ["url"]
            },
            handler=web.fetch
        )
        
        # GitHub Tool
        github = GitHubTool()
        self._register_tool(
            name="github_repos",
            description="List GitHub repositories for a user",
            input_schema={
                "type": "object",
                "properties": {
                    "username": {"type": "string", "description": "GitHub username"}
                },
                "required": ["username"]
            },
            handler=github.list_repos
        )
        
        self._register_tool(
            name="github_repo_info",
            description="Get information about a GitHub repository",
            input_schema={
                "type": "object",
                "properties": {
                    "owner": {"type": "string"},
                    "repo": {"type": "string"}
                },
                "required": ["owner", "repo"]
            },
            handler=github.get_repo_info
        )
    
    def _register_tool(self, name: str, description: str, 
                       input_schema: Dict, handler: Callable):
        """Register a single tool."""
        self._tools[name] = {
            "name": name,
            "description": description,
            "inputSchema": input_schema,
            "handler": handler
        }
    
    def _register_resources(self):
        """Register available resources."""
        self._resources["config://settings"] = self._get_config
        self._resources["logs://recent"] = self._get_logs
    
    def _get_config(self) -> Dict:
        """Return server configuration."""
        return {
            "server": "MCP Server",
            "version": "2.0.0",
            "tools_count": len(self._tools),
            "available_tools": list(self._tools.keys())
        }
    
    def _get_logs(self) -> List[Dict]:
        """Return recent logs."""
        return self._logs[-20:]
    
    # ---------------------------------------------------------
    # Request Handling (JSON-RPC style)
    # ---------------------------------------------------------
    
    def handle_request(self, request: Dict) -> Dict:
        """
        Handle incoming JSON-RPC style request.
        
        Args:
            request: JSON-RPC request object
            
        Returns:
            JSON-RPC response object
        """
        request_id = request.get("id")
        method = request.get("method", "")
        params = request.get("params", {})
        
        self._log("INFO", f"Handling request: {method}")
        
        try:
            # Route to appropriate handler
            if method == "tools/list":
                result = self._handle_tools_list()
            elif method == "tools/call":
                result = self._handle_tools_call(params)
            elif method == "resources/list":
                result = self._handle_resources_list()
            elif method == "resources/read":
                result = self._handle_resources_read(params)
            else:
                return self._error_response(request_id, -32601, f"Unknown method: {method}")
            
            return self._success_response(request_id, result)
            
        except Exception as e:
            self._log("ERROR", f"Request failed: {str(e)}")
            return self._error_response(request_id, -32000, str(e))
    
    def _handle_tools_list(self) -> Dict:
        """Return list of available tools."""
        tools = [
            {
                "name": t["name"],
                "description": t["description"],
                "inputSchema": t["inputSchema"]
            }
            for t in self._tools.values()
        ]
        return {"tools": tools}
    
    def _handle_tools_call(self, params: Dict) -> Dict:
        """Execute a tool and return result."""
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        if tool_name not in self._tools:
            raise ValueError(f"Unknown tool: {tool_name}")
        
        tool = self._tools[tool_name]
        handler = tool["handler"]
        
        self._log("INFO", f"Executing tool: {tool_name}")
        result = handler(**arguments)
        
        return {"content": result}
    
    def _handle_resources_list(self) -> Dict:
        """Return list of available resources."""
        resources = [{"uri": uri} for uri in self._resources.keys()]
        return {"resources": resources}
    
    def _handle_resources_read(self, params: Dict) -> Dict:
        """Read a resource by URI."""
        uri = params.get("uri")
        
        if uri not in self._resources:
            raise ValueError(f"Unknown resource: {uri}")
        
        content = self._resources[uri]()
        return {"content": content}
    
    def _success_response(self, request_id: int, result: Any) -> Dict:
        """Create success response."""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": result
        }
    
    def _error_response(self, request_id: int, code: int, message: str) -> Dict:
        """Create error response."""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": code, "message": message}
            }