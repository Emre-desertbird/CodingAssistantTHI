import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from mcp_client import MCPClient
import uvicorn

load_dotenv("password.env")

def create_app():
    """Application factory for FastAPI app."""
    app = FastAPI()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialize MCP Client
    mcp_client = MCPClient()

    # ---------------------------------------------------------
    # User-facing endpoints
    # ---------------------------------------------------------

    @app.post("/chat")
    async def chat_endpoint(request: Request):
        """
        Main chat endpoint.
        Passes messages through the MCP client.
        """
        body = await request.json()
        user_message = body.get("message", "").strip()

        if not user_message:
            raise HTTPException(status_code=400, detail="Missing 'message' field")

        try:
            result = mcp_client.send_chat_request(user_message)
            return result
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/suggestion")
    async def suggestion_endpoint(request: Request):
        """
        Code suggestion endpoint.
        Passes code, context, and task to MCP.
        """
        body = await request.json()

        code = body.get("code", "").strip()
        context = body.get("context")
        task = body.get("task", "improve").strip()

        if not code:
            raise HTTPException(status_code=400, detail="Missing 'code' field")

        try:
            result = mcp_client.send_suggestion_request(
                code=code,
                context=context,
                task=task
            )
            return result

        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/tools")
    async def list_tools():
        """List all available tools through MCP."""
        return {"tools": mcp_client.get_available_tools()}

    @app.post("/tools/{tool_name}")
    async def execute_tool(tool_name: str, request: Request):
        """Execute a specific tool through MCP."""
        try:
            body = await request.json()
            result = mcp_client.execute_tool(tool_name, body)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {
            "status": "healthy",
            "service": "mcp-host-application",
            "version": "2.0.0",
            "architecture": "MCP",
        }

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=3000, reload=True)