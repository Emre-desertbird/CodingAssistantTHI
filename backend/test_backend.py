import json
import os
import sys
from unittest.mock import patch, MagicMock

# ------------------------------------------------------------
# MCP Backend Test Suite
# ------------------------------------------------------------
# Comprehensive test runner for the MCP architecture.
# Tests all layers: Host Application, MCP Client, MCP Server, Tools
#
# Test Coverage:
# - Host Application endpoints (app.py)
# - MCP Client messaging (mcp_client.py)
# - MCP Server tool routing (mcp_server.py)
# - External tools (tools/*.py)
# ------------------------------------------------------------

from fastapi.testclient import TestClient
from app import create_app
from mcp_client import MCPClient
from mcp_server import MCPServer
from tools.groq_tool import GroqTool
from tools.file_tool import FileTool
from tools.web_tool import WebTool

# ============================================================
# HOST APPLICATION TESTS (app.py)
# ============================================================

def test_health_endpoint():
    """Test health endpoint returns proper response structure."""
    print("Testing health endpoint...")
    
    app = create_app()
    client = TestClient(app)
    
    response = client.get('/health')
    assert response.status_code == 200
    
    data = response.json()
    assert data['status'] == 'healthy'
    assert data['architecture'] == 'MCP'
    print("PASS: Health endpoint test passed")

def test_chat_endpoint_validation():
    """Test /chat endpoint input validation."""
    print("Testing /chat endpoint validation...")
    
    app = create_app()
    client = TestClient(app)
    
    try:
        # Test missing message field
        response = client.post('/chat', json={})
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        
        # Test empty message content
        response = client.post('/chat', json={"message": ""})
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        
        # Test whitespace-only message
        response = client.post('/chat', json={"message": "   "})
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        
        print("PASS: /chat endpoint validation test passed")
    except AssertionError as e:
        print(f"FAIL: {e}")
        raise

def test_chat_endpoint_success():
    """Test /chat endpoint with mocked MCP layers."""
    print("Testing /chat endpoint success case...")
    
    app = create_app()
    client = TestClient(app)
    
    with patch('mcp_client.MCPClient.send_chat_request') as mock_client:
        mock_client.return_value = {"content": {"response": "Mocked MCP response"}}
        
        response = client.post('/chat', json={"message": "Test message"})
        assert response.status_code == 200
        
        data = response.json()
        assert "content" in data
    
    print("PASS: /chat endpoint success test passed")

def test_suggestion_validation():
    """Test /suggestion endpoint validation."""
    print("Testing /suggestion endpoint validation...")

    app = create_app()
    client = TestClient(app)

    # Missing field
    response = client.post('/suggestion', json={})
    assert response.status_code == 400

    # Empty code
    response = client.post('/suggestion', json={"code": ""})
    assert response.status_code == 400

    # Whitespace
    response = client.post('/suggestion', json={"code": "   "})
    assert response.status_code == 400

    print("PASS: /suggestion endpoint validation test passed")

def test_suggestion_success():
    """Test /suggestion endpoint success case."""
    print("Testing /suggestion endpoint success case...")

    app = create_app()
    client = TestClient(app)

    with patch('mcp_client.MCPClient.send_suggestion_request') as mock_client:
        mock_client.return_value = {
                "suggestion": "Improved code",
                "task": "improve"
        }

        response = client.post('/suggestion', json={
            "code": "print('hi')",
            "task": "improve"
        })

        assert response.status_code == 200
        data = response.json()
        assert "suggestion" in data

    print("PASS: /suggestion endpoint success test passed")

def test_tools_list_endpoint():
    """Test /tools endpoint returns available tools."""
    print("Testing /tools endpoint...")
    
    app = create_app()
    client = TestClient(app)
    
    with patch('mcp_client.MCPClient.get_available_tools') as mock_tools:
        mock_tools.return_value = [
            {"name": "groq_chat", "description": "Test tool"}
        ]
        
        response = client.get('/tools')
        assert response.status_code == 200
        
        data = response.json()
        assert "tools" in data
    
    print("PASS: /tools endpoint test passed")


# ============================================================
# MCP CLIENT TESTS (mcp_client.py)
# ============================================================

def test_mcp_client_chat_request_format():
    """Test MCP Client creates proper JSON-RPC requests."""
    print("Testing MCP Client request format...")
    
    with patch.object(MCPServer, 'handle_request') as mock_server:
        mock_server.return_value = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"content": {"response": "Test"}}
        }
        
        client = MCPClient()
        client.send_chat_request("Hello")
        
        # Verify request format
        call_args = mock_server.call_args[0][0]
        assert call_args["jsonrpc"] == "2.0"
        assert call_args["method"] == "tools/call"
        assert "params" in call_args
    
    print("PASS: MCP Client request format test passed")

def test_mcp_client_suggestion_request_format():
    """Test MCP Client creates proper JSON-RPC request for suggestion."""
    print("Testing MCP Client suggestion request format...")

    with patch.object(MCPServer, 'handle_request') as mock_server:
        mock_server.return_value = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"suggestion": "Test suggestion"}
        }

        client = MCPClient()
        client.send_suggestion_request("print('hello')")

        call_args = mock_server.call_args[0][0]
        assert call_args["jsonrpc"] == "2.0"
        assert call_args["method"] == "tools/call"
        assert call_args["params"]["name"] == "groq_suggestion"

    print("PASS: MCP Client suggestion request format test passed")

def test_mcp_client_tool_execution():
    """Test MCP Client can execute tools."""
    print("Testing MCP Client tool execution...")
    
    with patch.object(MCPServer, 'handle_request') as mock_server:
        mock_server.return_value = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"content": {"entries": [], "count": 0}}
        }
        
        client = MCPClient()
        result = client.execute_tool("list_directory", {"path": "."})
        
        assert "content" in result
    
    print("PASS: MCP Client tool execution test passed")


# ============================================================
# MCP SERVER TESTS (mcp_server.py)
# ============================================================

def test_mcp_server_tools_list():
    """Test MCP Server returns list of registered tools."""
    print("Testing MCP Server tools/list...")
    
    server = MCPServer()
    
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {}
    }
    
    response = server.handle_request(request)
    
    assert "result" in response
    assert "tools" in response["result"]
    assert len(response["result"]["tools"]) > 0
    
    # Check tool structure
    tool = response["result"]["tools"][0]
    assert "name" in tool
    assert "description" in tool
    assert "inputSchema" in tool
    
    print("PASS: MCP Server tools/list test passed")


def test_mcp_server_unknown_method():
    """Test MCP Server handles unknown methods."""
    print("Testing MCP Server unknown method handling...")
    
    server = MCPServer()
    
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "unknown/method",
        "params": {}
    }
    
    response = server.handle_request(request)
    
    assert "error" in response
    assert response["error"]["code"] == -32601
    
    print("PASS: MCP Server unknown method test passed")


def test_mcp_server_unknown_tool():
    """Test MCP Server handles unknown tool calls."""
    print("Testing MCP Server unknown tool handling...")
    
    server = MCPServer()
    
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "nonexistent_tool", "arguments": {}}
    }
    
    response = server.handle_request(request)
    
    assert "error" in response
    
    print("PASS: MCP Server unknown tool test passed")


# ============================================================
# EXTERNAL TOOLS TESTS (tools/*.py)
# ============================================================

def test_groq_tool_validation():
    """Test Groq tool input validation."""
    print("Testing Groq tool validation...")
    
    tool = GroqTool()
    
    # Test empty message
    result = tool.chat("")
    assert "error" in result
    
    # Test whitespace message
    result = tool.chat("   ")
    assert "error" in result
    
    print("PASS: Groq tool validation test passed")


def test_groq_tool_missing_api_key():
    """Test Groq tool handles missing API key."""
    print("Testing Groq tool missing API key...")
    
    original_key = os.environ.get('GROQ_API_KEY')
    
    try:
        if 'GROQ_API_KEY' in os.environ:
            del os.environ['GROQ_API_KEY']
        
        tool = GroqTool()
        result = tool.chat("Hello")
        
        assert "error" in result
        assert "GROQ_API_KEY" in result["error"]
        
    finally:
        if original_key:
            os.environ['GROQ_API_KEY'] = original_key
    
    print("PASS: Groq tool missing API key test passed")


def test_file_tool_read():
    """Test File tool read functionality."""
    print("Testing File tool read...")
    
    tool = FileTool()
    
    # Test reading non-existent file
    result = tool.read("nonexistent_file.txt")
    assert "error" in result
    
    # Test directory traversal prevention
    result = tool.read("../../../etc/passwd")
    assert "error" in result
    
    print("PASS: File tool read test passed")


def test_file_tool_list_directory():
    """Test File tool list directory functionality."""
    print("Testing File tool list directory...")
    
    tool = FileTool()
    
    result = tool.list_dir(".")
    assert "entries" in result
    assert "count" in result
    assert result["count"] >= 0
    
    print("PASS: File tool list directory test passed")


def test_file_tool_directory_traversal():
    """Test File tool prevents directory traversal."""
    print("Testing File tool directory traversal prevention...")
    
    tool = FileTool()
    
    # Test read traversal
    result = tool.read("../secret.txt")
    assert "error" in result
    
    # Test write traversal
    result = tool.write("../../malicious.txt", "bad content")
    assert "error" in result
    
    print("PASS: File tool directory traversal test passed")


def test_web_tool_validation():
    """Test Web tool URL validation."""
    print("Testing Web tool URL validation...")
    
    tool = WebTool()
    
    # Test invalid URL (no protocol)
    result = tool.fetch("example.com")
    assert "error" in result
    
    print("PASS: Web tool URL validation test passed")


# ============================================================
# INTEGRATION TESTS
# ============================================================

def test_full_mcp_flow():
    """Test complete MCP request flow with mocked external API."""
    print("Testing full MCP flow...")
    
    with patch('tools.groq_tool.requests.post') as mock_post:
        # Mock Groq API response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello from Groq!"}}]
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response
        
        # Set API key
        original_key = os.environ.get('GROQ_API_KEY')
        os.environ['GROQ_API_KEY'] = 'test_key'
        
        try:
            # Create MCP stack
            client = MCPClient()
            result = client.send_chat_request("Test message")
            
            assert "content" in result
            assert "response" in result["content"]
            assert result["content"]["response"] == "Hello from Groq!"
        finally:
            if original_key:
                os.environ['GROQ_API_KEY'] = original_key
            else:
                del os.environ['GROQ_API_KEY']
    
    print("PASS: Full MCP flow test passed")


def test_think_tag_removal():
    """Test think tag removal in Groq tool."""
    print("Testing think tag removal...")
    
    with patch('tools.groq_tool.requests.post') as mock_post:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello<think>internal</think> world!"}}]
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response
        
        # Set API key
        original_key = os.environ.get('GROQ_API_KEY')
        os.environ['GROQ_API_KEY'] = 'test_key'
        
        try:
            tool = GroqTool()
            result = tool.chat("Test")
            
            assert result["response"] == "Hello world!"
        finally:
            if original_key:
                os.environ['GROQ_API_KEY'] = original_key
            else:
                del os.environ['GROQ_API_KEY']
    
    print("PASS: Think tag removal test passed")

def test_full_suggestion_flow():
    """Test full suggestion flow with mocked Groq API."""
    print("Testing full suggestion flow...")

    with patch('tools.groq_tool.requests.post') as mock_post:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Refactored code"}}]
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        original_key = os.environ.get('GROQ_API_KEY')
        os.environ['GROQ_API_KEY'] = 'test_key'

        try:
            client = MCPClient()
            result = client.send_suggestion_request("bad_code = 1")

            # FIX: Your MCP client returns {"content": {...}}
            assert "content" in result
            assert "suggestion" in result["content"]
            assert result["content"]["suggestion"] == "Refactored code"

        finally:
            if original_key:
                os.environ['GROQ_API_KEY'] = original_key
            else:
                del os.environ['GROQ_API_KEY']

    print("PASS: Full suggestion flow test passed")

# ============================================================
# MAIN
# ============================================================

def main():
    """Run all tests and report results."""
    print("=" * 60)
    print("Running MCP Backend Test Suite")
    print("=" * 60)
    
    tests = [
        # Host Application Tests
        test_health_endpoint,
        test_chat_endpoint_validation,
        test_chat_endpoint_success,
        test_suggestion_validation,
        test_suggestion_success,
        test_tools_list_endpoint,
        
        # MCP Client Tests
        test_mcp_client_chat_request_format,
        test_mcp_client_suggestion_request_format,
        test_mcp_client_tool_execution,
        
        # MCP Server Tests
        test_mcp_server_tools_list,
        test_mcp_server_unknown_method,
        test_mcp_server_unknown_tool,
        
        # External Tools Tests
        test_groq_tool_validation,
        test_groq_tool_missing_api_key,
        test_file_tool_read,
        test_file_tool_list_directory,
        test_file_tool_directory_traversal,
        test_web_tool_validation,
        
        # Integration Tests
        test_full_mcp_flow,
        test_think_tag_removal,
        test_full_suggestion_flow,
    ]
    
    failed_tests = []
    passed_count = 0
    
    for test in tests:
        try:
            test()
            passed_count += 1
        except Exception as e:
            print(f"FAIL: {test.__name__} failed: {e}")
            failed_tests.append(test.__name__)
    
    print("=" * 60)
    print(f"Results: {passed_count}/{len(tests)} tests passed")
    
    if failed_tests:
        print(f"Failed tests: {', '.join(failed_tests)}")
        return 1
    else:
        print("All tests passed!")
        return 0


if __name__ == "__main__":
    sys.exit(main())