import os, re, requests
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from chat_history import add_message, clear_history, get_history_for_context, format_history_for_llm, load_history

# ------------------------------------------------------------
# Flask Backend for Groq API Integration
# -------- chat history supported --------
# This service accepts POST requests at /groq and forwards them
# to the Groq API for chat completions. It expects a JSON body:
# {
#   "message": "user text"
# }
# The response will be a JSON object:
# {
#   "response": "assistant reply"
# }
# Chat history is persisted and included in LLM context.
# ------------------------------------------------------------

# Load environment variables from password.env
load_dotenv("password.env")

app = Flask(__name__)

# Environment variables
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


@app.route("/groq", methods=["POST"])
def groq_demo():
    try:
        # Extract user message from request body
        body = request.get_json(force=True)
        user_message = body.get("message", "").strip()
        mode = body.get("mode", "chat")
        
        # For suggestion mode, extract code context
        if mode == "get-suggestions" and "context" in body:
            context = body["context"]
            if context.get("kind") == "suggestion":
                code = context.get("code", "")
                # You can prepend the code to the message or handle it specially
                if not user_message:
                    user_message = f"Improve this code:\n{code}\nReturn only the improved code."
                else:
                    user_message = f"Code to improve:\n{code}\n\nUser instructions: {user_message}\n\nReturn only the improved code."

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        # Add user message to history
        add_message("user", user_message, mode)

        # Build conversation context with history
        history_messages = get_history_for_context(limit=10)
        messages_for_llm = []
        
        # Include previous conversation context
        history_context = format_history_for_llm(history_messages[:-1])  # Exclude the message we just added
        if history_context:
            messages_for_llm.append({
                "role": "system",
                "content": history_context
            })
        
        # Add current user message
        messages_for_llm.append({
            "role": "user",
            "content": user_message
        })

        # Prepare Groq API request
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "qwen/qwen3-32b",
            "messages": messages_for_llm
        }

        # Send request to Groq API
        response = requests.post(GROQ_URL, headers=headers, json=data)

        # Handle HTTP errors from Groq
        if response.status_code != 200:
            return jsonify({"error": response.text}), response.status_code

        result = response.json()

        # Extract assistant response safely
        if "choices" not in result or not result["choices"]:
            return jsonify({"error": "Unexpected response format"}), 500

        content = result["choices"][0]["message"]["content"]
        # Remove internal <think> tags if present
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()

        # Add assistant response to history
        add_message("assistant", content, mode)

        return jsonify({"response": content})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/history", methods=["GET"])
def get_history():
    """
    Retrieve chat history.
    Optional query parameter: limit (default: 50)
    """
    try:
        limit = request.args.get("limit", 50, type=int)
        history = load_history()
        
        # Return only the last 'limit' messages
        return jsonify({
            "success": True,
            "history": history[-limit:] if history else [],
            "total": len(history)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/history", methods=["DELETE"])
def clear_chat_history():
    """
    Clear all chat history.
    """
    try:
        clear_history()
        return jsonify({
            "success": True,
            "message": "Chat history cleared."
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500



if __name__ == "__main__":
    # Run on all network interfaces for local and LAN access
    app.run(host="0.0.0.0", port=3000, debug=True)