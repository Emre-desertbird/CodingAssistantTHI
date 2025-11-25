import json
from typing import Any, Dict, List, Optional
from mcp_server import MCPServer

class MCPClient:
    """
    MCP Client - Messenger between Host Application and MCP Server.
    Handles communication protocol and message formatting.
    """
    
    def __init__(self):
        """Initialize client with connection to MCP Server."""
        self.server = MCPServer()
        self._request_id = 0
    
    def _create_request(self, method: str, params: Dict = None) -> Dict:
        """Create a JSON-RPC style request."""
        self._request_id += 1
        return {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": method,
            "params": params or {}
        }
    
    def _send_request(self, request: Dict) -> Dict:
        """Send request to MCP Server and get response."""
        return self.server.handle_request(request)
    
    # ---------------------------------------------------------
    # Public API - Methods for Host Application
    # ---------------------------------------------------------
    
    def send_chat_request(self, message: str, model: str = None) -> Dict:
        """
        Send a chat message through MCP to LLM.
        
        Args:
            message: User message to send
            model: Optional model override
            
        Returns:
            Response from LLM via MCP Server
        """
        request = self._create_request(
            method="tools/call",
            params={
                "name": "groq_chat",
                "arguments": {
                    "message": message,
                    "model": model
                }
            }
        )
        
        response = self._send_request(request)
        
        if "error" in response:
            raise Exception(response["error"]["message"])
        
        return response.get("result", {})
    
    def send_suggestion_request(self, code: str, context: str = None, task: str = "improve") -> dict:
        """
        Code suggestion request via MCP.
        Calls MCP tool 'suggestion'.
        """
        request = self._create_request(
            method="tools/call",
            params={
                "name": "groq_suggestion",
                "arguments": {
                    "code": code,
                    "context": context,
                    "task": task
                }
            }
        )

        response = self._send_request(request)

        if "error" in response:
            raise Exception(response["error"]["message"])

        return response.get("result", {})
    
    def get_available_tools(self) -> List[Dict]:
        """
        Get list of all available tools from MCP Server.
        
        Returns:
            List of tool definitions
        """
        request = self._create_request(method="tools/list")
        response = self._send_request(request)
        return response.get("result", {}).get("tools", [])
    
    def execute_tool(self, tool_name: str, arguments: Dict = None) -> Dict:
        """
        Execute a specific tool on MCP Server.
        
        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments
            
        Returns:
            Tool execution result
        """
        request = self._create_request(
            method="tools/call",
            params={
                "name": tool_name,
                "arguments": arguments or {}
            }
        )
        
        response = self._send_request(request)
        
        if "error" in response:
            raise Exception(response["error"]["message"])
        
        return response.get("result", {})
    
    def get_resource(self, uri: str) -> Dict:
        """
        Fetch a resource from MCP Server.
        
        Args:
            uri: Resource URI (e.g., "config://settings")
            
        Returns:
            Resource content
        """
        request = self._create_request(
            method="resources/read",
            params={"uri": uri}
        )
        
        response = self._send_request(request)
        return response.get("result", {})
    
    def list_resources(self) -> List[Dict]:
        """Get list of available resources."""
        request = self._create_request(method="resources/list")
        response = self._send_request(request)
        return response.get("result", {}).get("resources", [])