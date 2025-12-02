import os, re, requests
from flask import Flask, jsonify, request
from dotenv import load_dotenv

# ------------------------------------------------------------
# Flask Backend with Ollama (Primary) + Groq (Fallback)
# ------------------------------------------------------------
# This service accepts POST requests at /chat and forwards them
# to the local Ollama cluster first. If Ollama is unavailable,
# it falls back to the Groq API.
#
# Request JSON body:
# {
#   "message": "user text",
#   "model": "optional model name"  
# }
# Response JSON:
# {
#   "response": "assistant reply",
#   "source": "ollama" or "groq"
# }
# ------------------------------------------------------------

# Load environment variables from password.env
load_dotenv("password.env")

app = Flask(__name__)

# Environment variables
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

# Ollama service URL (Kubernetes internal DNS)
# Format: <service-name>.<namespace>.svc.cluster.local:<port>
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama-service.model-hosting.svc.cluster.local:11434")

# Default models
DEFAULT_OLLAMA_MODEL = os.getenv("DEFAULT_OLLAMA_MODEL", "qwen2.5-coder:7b")
DEFAULT_GROQ_MODEL = os.getenv("DEFAULT_GROQ_MODEL", "qwen/qwen3-32b")

# Timeout for Ollama requests (seconds)
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "30"))


def call_ollama(message: str, model: str = None) -> dict:
    """
    Call the Ollama API for chat completion.
    Returns dict with 'success', 'response', and 'error' keys.
    """
    model = model or DEFAULT_OLLAMA_MODEL
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": model,
                "messages": [{"role": "user", "content": message}],
                "stream": False
            },
            timeout=OLLAMA_TIMEOUT
        )
        
        if response.status_code == 200:
            result = response.json()
            content = result.get("message", {}).get("content", "")
            return {"success": True, "response": content, "error": None}
        else:
            return {"success": False, "response": None, "error": f"Ollama returned {response.status_code}"}
    
    except requests.exceptions.Timeout:
        return {"success": False, "response": None, "error": "Ollama request timed out"}
    except requests.exceptions.ConnectionError:
        return {"success": False, "response": None, "error": "Cannot connect to Ollama"}
    except Exception as e:
        return {"success": False, "response": None, "error": str(e)}


def call_groq(message: str, model: str = None) -> dict:
    """
    Call the Groq API for chat completion (fallback).
    Returns dict with 'success', 'response', and 'error' keys.
    """
    model = model or DEFAULT_GROQ_MODEL
    try:
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": model,
            "messages": [{"role": "user", "content": message}]
        }
        
        response = requests.post(GROQ_URL, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            if "choices" in result and result["choices"]:
                content = result["choices"][0]["message"]["content"]
                # Remove internal <think> tags if present
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                return {"success": True, "response": content, "error": None}
            else:
                return {"success": False, "response": None, "error": "Unexpected Groq response format"}
        else:
            return {"success": False, "response": None, "error": f"Groq returned {response.status_code}: {response.text}"}
    
    except Exception as e:
        return {"success": False, "response": None, "error": str(e)}


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint for Kubernetes probes."""
    return jsonify({"status": "healthy"}), 200


@app.route("/ollama/status", methods=["GET"])
def ollama_status():
    """Check if Ollama is reachable and list available models."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            model_names = [m.get("name") for m in models]
            return jsonify({"status": "available", "models": model_names, "url": OLLAMA_URL})
        else:
            return jsonify({"status": "error", "message": f"Status code: {response.status_code}"}), 503
    except Exception as e:
        return jsonify({"status": "unavailable", "error": str(e)}), 503


@app.route("/models", methods=["GET"])
def list_models():
    """List all available models from Ollama."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            models_data = response.json().get("models", [])
            models = []
            for m in models_data:
                models.append({
                    "name": m.get("name"),
                    "size": m.get("size"),
                    "parameter_size": m.get("details", {}).get("parameter_size"),
                    "family": m.get("details", {}).get("family")
                })
            return jsonify({
                "source": "ollama",
                "models": models,
                "default": DEFAULT_OLLAMA_MODEL
            })
        else:
            # Fallback: return Groq as only option
            return jsonify({
                "source": "groq",
                "models": [{"name": DEFAULT_GROQ_MODEL, "size": None, "parameter_size": None, "family": "groq"}],
                "default": DEFAULT_GROQ_MODEL,
                "warning": "Ollama unavailable, using Groq fallback"
            })
    except Exception as e:
        # Fallback: return Groq as only option
        return jsonify({
            "source": "groq",
            "models": [{"name": DEFAULT_GROQ_MODEL, "size": None, "parameter_size": None, "family": "groq"}],
            "default": DEFAULT_GROQ_MODEL,
            "warning": "Ollama unavailable, using Groq fallback"
        })


@app.route("/chat", methods=["POST"])
def chat():
    """
    Primary endpoint for chat completion.
    Tries Ollama first, falls back to Groq if unavailable.
    """
    try:
        body = request.get_json(force=True)
        user_message = body.get("message", "").strip()
        model = body.get("model")  # Optional: specify model
        force_groq = body.get("force_groq", False)  # Optional: force Groq

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        # Try Ollama first (unless force_groq is set)
        if not force_groq:
            ollama_result = call_ollama(user_message, model)
            if ollama_result["success"]:
                return jsonify({
                    "response": ollama_result["response"],
                    "source": "ollama",
                    "model": model or DEFAULT_OLLAMA_MODEL
                })
            
            # Log Ollama failure for debugging
            app.logger.warning(f"Ollama failed: {ollama_result['error']}, falling back to Groq")

        # Fallback to Groq
        fallback_model = DEFAULT_GROQ_MODEL
        groq_result = call_groq(user_message, fallback_model)
        if groq_result["success"]:
            return jsonify({
                "response": groq_result["response"],
                "source": "groq",
                "model": model or DEFAULT_GROQ_MODEL,
                "fallback_reason": ollama_result.get("error") if not force_groq else "forced"
            })
        
        # Both failed
        return jsonify({
            "error": "Both Ollama and Groq failed",
            "ollama_error": ollama_result.get("error") if not force_groq else None,
            "groq_error": groq_result["error"]
        }), 503

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Keep the old /groq endpoint for backward compatibility
@app.route("/groq", methods=["POST"])
def groq_demo():
    """
    Legacy endpoint - directly calls Groq API.
    """
    try:
        body = request.get_json(force=True)
        user_message = body.get("message", "").strip()

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        result = call_groq(user_message)
        if result["success"]:
            return jsonify({"response": result["response"]})
        else:
            return jsonify({"error": result["error"]}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # Run on all network interfaces for local and LAN access
    app.run(host="0.0.0.0", port=3000, debug=True)