from flask import Flask, jsonify, request
import os
from dotenv import load_dotenv
import re
import requests

# Load the API key from password.env
load_dotenv("password.env")

app = Flask(__name__)


GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

# POST endpoint for Groq
@app.route("/groq", methods=["POST"])
def groq_demo():
    try:
        body = request.get_json()
        user_message = body.get("message", "")

        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }

        data = {
            "model": "qwen/qwen3-32b",
            "messages": [{"role": "user", "content": user_message}]
        }

        response = requests.post(GROQ_URL, headers=headers, json=data)

        # If request failed, return Groq’s error JSON
        if response.status_code != 200:
            return jsonify({"error": response.text}), response.status_code

        result = response.json()

        # Ensure choices exist
        if "choices" not in result:
            return jsonify({"error": result}), 500

        content = result["choices"][0]["message"]["content"]
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
        return jsonify({"response": content})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000, debug=True)