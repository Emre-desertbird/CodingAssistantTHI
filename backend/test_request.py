import requests
import json


# ------------------------------------------------------------
# MCP Backend Test Client
# ------------------------------------------------------------
# Interactive test script for the MCP Flask backend.
# Tests all endpoints: /chat, /tools, /tools/<name>, /health
# ------------------------------------------------------------


BASE_URL = "http://localhost:3000"


def print_response(name: str, response):
    """Pretty print a response."""
    print(f"\n{'='*50}")
    print(f"TEST: {name}")
    print(f"{'='*50}")
    print(f"Status: {response.status_code}")
    try:
        data = response.json()
        print(f"Response:\n{json.dumps(data, indent=2)}")
    except:
        print(f"Response: {response.text}")


def test_health():
    """Test health endpoint."""
    response = requests.get(f"{BASE_URL}/health")
    print_response("Health Check", response)
    return response.ok


def test_chat(message: str = "Hello, how are you today?"):
    """Test chat endpoint."""
    payload = {"message": message}
    response = requests.post(f"{BASE_URL}/chat", json=payload)
    print_response(f"Chat: '{message}'", response)
    return response.ok

def test_suggestion(code: str = "def add(x,y): return x+y"):
    payload = {
        "code": code,
        "context": "math function",
        "task": "improve"
    }
    response = requests.post(f"{BASE_URL}/suggestion", json=payload)
    print_response("Suggestion", response)
    return response.ok

def test_list_tools():
    """Test list tools endpoint."""
    response = requests.get(f"{BASE_URL}/tools")
    print_response("List Tools", response)
    return response.ok


def test_execute_tool(tool_name: str, arguments: dict):
    """Test execute tool endpoint."""
    response = requests.post(
        f"{BASE_URL}/tools/{tool_name}",
        json=arguments
    )
    print_response(f"Execute Tool: {tool_name}", response)
    return response.ok


def run_all_tests():
    """Run all tests."""
    print("\n" + "="*60)
    print("MCP BACKEND TEST CLIENT")
    print("="*60)
    print(f"Target: {BASE_URL}")
    
    results = []
    
    # Health Check
    try:
        results.append(("Health", test_health()))
    except requests.RequestException as e:
        print(f"\nERROR: Cannot connect to server at {BASE_URL}")
        print(f"Make sure the server is running: python app.py")
        return
    
    # List Tools
    results.append(("List Tools", test_list_tools()))
    
    # Chat Test
    results.append(("Chat", test_chat("Hello, what tools do you have available?")))
    
    # suggestion Test
    results.append(("Suggestion", test_suggestion("def add(x,y): return x+y")))
    
    # Execute Tools
    results.append(("Tool: list_directory", 
                   test_execute_tool("list_directory", {"path": "."})))
    
    results.append(("Tool: file_read", 
                   test_execute_tool("file_read", {"filepath": "requirements.txt"})))
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    
    for name, ok in results:
        status = "✓ PASS" if ok else "✗ FAIL"
        print(f"  {status}: {name}")
    
    print(f"\nResults: {passed}/{total} tests passed")


def interactive_mode():
    """Interactive mode for testing."""
    print("\n" + "="*60)
    print("MCP BACKEND INTERACTIVE TEST CLIENT")
    print("="*60)
    print("Commands:")
    print("  chat <message>     - Send a chat message")
    print("  suggestion <code>  - Get code suggestion")
    print("  tools              - List available tools")
    print("  exec <tool> <json> - Execute a tool")
    print("  health             - Check server health")
    print("  quit               - Exit")
    print("="*60)
    
    while True:
        try:
            cmd = input("\n> ").strip()
            
            if not cmd:
                continue
            
            if cmd == "quit" or cmd == "exit":
                break
            
            elif cmd == "health":
                test_health()
            
            elif cmd == "tools":
                test_list_tools()
            
            elif cmd.startswith("chat "):
                message = cmd[5:].strip()
                test_chat(message)

            elif cmd.startswith("suggestion "):
                code = cmd[15:].strip()
                test_suggestion(code)
            
            elif cmd.startswith("exec "):
                parts = cmd[5:].strip().split(" ", 1)
                tool_name = parts[0]
                args = json.loads(parts[1]) if len(parts) > 1 else {}
                test_execute_tool(tool_name, args)
            
            else:
                print("Unknown command. Type 'quit' to exit.")
                
        except KeyboardInterrupt:
            break
        except json.JSONDecodeError as e:
            print(f"Invalid JSON: {e}")
        except Exception as e:
            print(f"Error: {e}")
    
    print("\nGoodbye!")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "-i":
        interactive_mode()
    else:
        run_all_tests()