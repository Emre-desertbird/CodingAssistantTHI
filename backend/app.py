import os
from flask import Flask, jsonify
from dotenv import load_dotenv
from controller import api_bp
from hooks import hooks_bp

# ------------------------------------------------------------
# Flask Backend with Groq (Primary) integrating chat history.
# Ollama used for chat fallback; Groq used for code review.
# ------------------------------------------------------------

# Load environment variables from password.env
load_dotenv("password.env")

app = Flask(__name__)

app.register_blueprint(api_bp)
app.register_blueprint(hooks_bp)

def warmup_models():
    """Warmup call to preload models on Ollama"""
    from service import call_ollama, DEFAULT_OLLAMA_MODEL
    print(f"Warming up model {DEFAULT_OLLAMA_MODEL}...")
    result = call_ollama("Hello", DEFAULT_OLLAMA_MODEL)
    if result["success"]:
        print(f"Model {DEFAULT_OLLAMA_MODEL} is ready!")
    else:
        print(f"Model warmup failed (will use on-demand loading): {result.get('error')}")

if __name__ == "__main__":
    # Warmup models before accepting requests
    warmup_models()
    
    # Run on all network interfaces for local and LAN access
    # Make port configurable to avoid conflicts; disable reloader on Windows
    port = int(os.getenv("PORT", os.getenv("BACKEND_PORT", "3000")))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug, use_reloader=False, threaded=True)