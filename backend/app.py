import os, re, requests
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from typing import Optional, Dict, List
from chat_history import add_message, clear_history, get_history_for_context, format_history_for_llm, load_history

# ------------------------------------------------------------
# Flask Backend with Groq (Primary) integrating chat history.
# Ollama used for chat fallback; Groq used for code review.
# ------------------------------------------------------------

# Load environment variables from password.env
load_dotenv("password.env")

app = Flask(__name__)

# Environment variables
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_URL = os.getenv("GROQ_URL", "https://api.groq.com/openai/v1/chat/completions")

# Ollama service URL (Kubernetes internal DNS)
# Format: <service-name>.<namespace>.svc.cluster.local:<port>
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama-service.model-hosting.svc.cluster.local:11434")

# Default models
DEFAULT_OLLAMA_MODEL = os.getenv("DEFAULT_OLLAMA_MODEL", "qwen2.5-coder:7b")
DEFAULT_FALLBACK_MODEL = os.getenv("DEFAULT_FALLBACK_MODEL", "qwen/qwen3-32b")

# Timeout for Ollama requests (seconds)
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "30"))

# --- LLM Helper Functions (Unchanged) ---
    
@app.route("/chat", methods=["POST"])
def chat():
    """
    Primary endpoint for chat completion.
    Tries Ollama first, falls back to Groq if unavailable.
    """
    try:
         # Extract user message from request body
        body = request.get_json(force=True)
        user_message = body.get("message", "").strip()
        model = body.get("model") 
        mode = body.get("mode", "chat")
        force_groq = body.get("force_groq", False) 
        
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
        history_context = format_history_for_llm(history_messages[:-1])
        if history_context:
            messages_for_llm.append({"role": "system", "content": history_context})

        # Add current user message
        messages_for_llm.append({"role": "user", "content": user_message})

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        ollama_result = {"success": False, "error": "Not attempted"}
        if not force_groq:
            ollama_result = call_ollama(messages_for_llm, model)
            if ollama_result["success"]:
                # Add assistant response to history
                add_message("assistant", ollama_result["response"], mode)
                return jsonify({
                    "response": ollama_result["response"],
                    "source": "ollama",
                    "model": model or DEFAULT_OLLAMA_MODEL
                })
            app.logger.warning(f"Ollama failed: {ollama_result['error']}, falling back to Groq")

        # Fallback to Groq
        groq_result = call_groq(messages_for_llm, DEFAULT_FALLBACK_MODEL)
        if groq_result["success"]:
            add_message("assistant", groq_result["response"], mode)
            return jsonify({
                "response": groq_result["response"],
                "source": "groq",
                "model": model or DEFAULT_FALLBACK_MODEL,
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
    
# --- LLM Helper Functions (Unchanged) ---
def call_ollama(message: List[Dict[str, str]] | str, model: str = None, system_prompt: Optional[str] = None) -> dict:
    """
    Call the Ollama API for chat completion.
    """
    model = model or DEFAULT_OLLAMA_MODEL
    messages = []
    if isinstance(message, list):
        messages = message
    else:
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": message})

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False
            },
            timeout=OLLAMA_TIMEOUT
        )
        
        if response.status_code == 200:
            result = response.json()
            content = result.get("message", {}).get("content", "")
            return {"success": True, "response": content, "error": None}
        else:
            return {"success": False, "response": None, "error": f"Ollama returned {response.status_code}: {response.text}"}
    
    except requests.exceptions.Timeout:
        return {"success": False, "response": None, "error": "Ollama request timed out"}
    except requests.exceptions.ConnectionError:
        return {"success": False, "response": None, "error": "Cannot connect to Ollama"}
    except Exception as e:
        return {"success": False, "response": None, "error": str(e)}
<<<<<<< HEAD
    
=======


>>>>>>> 5396715 (Implemented Pre-commit-Hook)
def call_groq(message: List[Dict[str, str]] | str, model: str = None, system_prompt: Optional[str] = None) -> dict:
    """
    Call the Groq API for chat completion (used directly for code review).
    """
    model = model or DEFAULT_FALLBACK_MODEL
    messages = []
    if isinstance(message, list):
        messages = message
    else:
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": message})

    try:
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": model,
            "messages": messages
        }
        
        response = requests.post(GROQ_URL, headers=headers, json=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            if "choices" in result and result["choices"]:
                content = result["choices"][0]["message"]["content"]
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                return {"success": True, "response": content, "error": None}
            else:
                return {"success": False, "response": None, "error": "Unexpected Groq response format"}
        else:
            return {"success": False, "response": None, "error": f"Groq returned {response.status_code}: {response.text}"}
    
    except Exception as e:
<<<<<<< HEAD
        return {"success": False, "response": None, "error": str(e)} 
=======
        return {"success": False, "response": None, "error": str(e)}

@app.route("/code-review", methods=["POST"])
def code_review_endpoint():
    """
    Dedicated endpoint for structured code review, now using ONLY the Groq API.
    """
    try:
        body = request.get_json(force=True)
        code_content = body.get("code", "")
        file_path = body.get("path", "unspecified_file")
        review_instructions = body.get("review_instructions", "")

        if not code_content:
            return jsonify({"error": "Missing 'code' field"}), 400

        # --- Define Clear LLM Prompts ---
        system_prompt = (
            "You are a critical but constructive Code Review Bot. Analyze the provided code for security, "
            "maintainability, performance, and best practices (e.g., type hinting, efficiency). "
            "Respond ONLY with a list of bullet points detailing the issues found. "
            "If no issues are found that warrant blocking a commit, respond ONLY with the exact phrase: 'Review OK'."
        )
        
        user_prompt = f"Please review the code from file '{file_path}'. Specific instructions: {review_instructions or 'None'}\n\n```\n{code_content}\n```"

        # --- Direct Call to Groq (No Ollama, No Fallback) ---
        groq_result = call_groq(user_prompt, DEFAULT_GROQ_MODEL, system_prompt)
        
        if not groq_result["success"]:
            # If Groq fails (e.g., API key issue, network error)
            return jsonify({
                "error": f"Groq API call failed: {groq_result['error']}",
                "source": "groq"
            }), 500

        content = groq_result["response"].strip()
        
        # --- Evaluate Result ---
        if "Review OK" in content:
            return jsonify({
                "status": "OK", 
                "source": "groq", 
                "model": DEFAULT_GROQ_MODEL
            }), 200
        else:
            # Issues found
            return jsonify({
                "status": "FAILED", 
                "issues": content.split('\n'), 
                "source": "groq",
                "model": DEFAULT_GROQ_MODEL
            }), 200

    except Exception as e:
        app.logger.error(f"Error in /code-review: {e}")
        return jsonify({"error": str(e)}), 500

>>>>>>> 5396715 (Implemented Pre-commit-Hook)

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
    """List all available models from Ollama (with Groq fallback in case of Ollama failure)."""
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
                "models": [{"name": DEFAULT_FALLBACK_MODEL, "size": None, "parameter_size": None, "family": "groq"}],
                "default": DEFAULT_FALLBACK_MODEL,
                "warning": "Ollama unavailable, using Groq fallback"
            })
    except Exception as e:
        # Fallback: return Groq as only option
        return jsonify({
            "source": "groq",
            "models": [{"name": DEFAULT_FALLBACK_MODEL, "size": None, "parameter_size": None, "family": "groq"}],
            "default": DEFAULT_FALLBACK_MODEL,
            "warning": "Ollama unavailable, using Groq fallback"
        })
    

@app.route("/history", methods=["GET"])
def get_history():
    """
    Retrieve chat history.
    Optional query parameter: limit (default: 50)
    """
    try:
<<<<<<< HEAD
        limit = request.args.get("limit", 50, type=int)
        history = load_history()
=======
        body = request.get_json(force=True)
        user_message = body.get("message", "").strip()
        model = body.get("model") 
        force_groq = body.get("force_groq", False) 

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        ollama_result = {"success": False, "error": "Not attempted"} 
        
        # Try Ollama first (unless force_groq is set)
        if not force_groq:
            # Note: We don't pass system_prompt here to keep it backward compatible with the simple chat function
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
>>>>>>> 5396715 (Implemented Pre-commit-Hook)
        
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