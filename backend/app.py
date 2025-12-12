import os, re, requests
from flask import Flask, jsonify, request
from dotenv import load_dotenv

# ------------------------------------------------------------
# Flask Backend for Groq API Integration
# ------------------------------------------------------------
# This service accepts POST requests at /groq and forwards them
# to the Groq API for chat completions. It expects a JSON body:
# {
#   "message": "user text"
# }
# The response will be a JSON object:
# {
#   "response": "assistant reply"
# }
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

        if (mode == "get-suggestions" or mode == "code-summary") and "context" in body:
            context = body["context"]
            if context.get("kind") == "suggestion":
                code = context.get("code", "")
                # You can prepend the code to the message or handle it specially
                # Build a clear prompt to return only code
                if not user_message:
                    user_message = (
                        f"Improve this code. "
                        f"Return ONLY the improved code with no explanations, "
                        f"no markdown code blocks, no comments about what you changed, "
                        f"and no text before or after the code.\n\n{code}"
                    )
                else:
                    user_message = (
                        f"Improve this code based on these instructions: {user_message}\n\n"
                        f"Code to improve:\n{code}\n\n"
                        f"Return ONLY the improved code with no explanations, "
                        f"no markdown code blocks, no comments about what you changed, "
                        f"and no text before or after the code."
                    )
            kind = context.get("kind")
            code = context.get("code", "")

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400
        
        # Prepare Groq API request
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "qwen/qwen3-32b",
            "messages": [{"role": "user", "content": user_message}]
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

        return jsonify({"response": content})
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # Run on all network interfaces for local and LAN access
    app.run(host="0.0.0.0", port=3000, debug=True)