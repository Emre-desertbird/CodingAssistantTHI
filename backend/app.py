import os, re, requests
from flask import Flask, jsonify, request
from dotenv import load_dotenv
from typing import Optional, Dict, List
from chat_history import format_history_for_llm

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
DEFAULT_GROQ_MODEL = os.getenv("DEFAULT_GROQ_MODEL", "llama-3.1-8b-instant")

MODEL_MANAGER_URL = os.getenv("MODEL_MANAGER_URL", "http://model-manager-service.model-hosting.svc.cluster.local:8080")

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

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        # Build conversation context with client-provided history (session-local)
        history_messages = body.get("history", [])
        if not isinstance(history_messages, list):
            history_messages = []
        history_messages = history_messages[-10:]
        messages_for_llm = []

        # Include previous conversation context
        history_context = format_history_for_llm(history_messages)
        if history_context:
            messages_for_llm.append({"role": "system", "content": history_context})

        # Add current user message
        messages_for_llm.append({"role": "user", "content": user_message})

        ollama_result = {"success": False, "error": "Not attempted"}
        if not force_groq:
            ollama_result = call_ollama(messages_for_llm, model)
            if ollama_result["success"]:
                return jsonify({
                    "response": ollama_result["response"],
                    "source": "ollama",
                    "model": model or DEFAULT_OLLAMA_MODEL
                })
            app.logger.warning(f"Ollama failed: {ollama_result['error']}, falling back to Groq")

        # Fallback to Groq
        groq_result = call_groq(messages_for_llm, DEFAULT_FALLBACK_MODEL)
        if groq_result["success"]:
            return jsonify({
                "response": groq_result["response"],
                "source": "groq",
                "model": DEFAULT_FALLBACK_MODEL,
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
        return {"success": False, "response": None, "error": str(e)}

@app.route("/code-review", methods=["POST"])
def code_review_endpoint():
    """
    Dedicated endpoint for structured code review.
    Uses Ollama (server/cluster) first, falls back to Groq (cloud) if unavailable.
    """
    try:
        try:
            body = request.get_json(force=True)
        except Exception as json_err:
            app.logger.error(f"JSON parse error: {json_err}")
            raw_body = request.get_data(as_text=True)
            app.logger.error(f"Raw request body length: {len(raw_body)}")
            app.logger.error(f"Raw body (first 500 chars): {raw_body[:500]}")
            app.logger.error(f"Raw body repr: {repr(raw_body[:200])}")
            app.logger.error(f"Content-Type: {request.content_type}")
            return jsonify({"error": f"Invalid JSON: {str(json_err)}"}), 400
        
        app.logger.info(f"Received body keys: {list(body.keys())}")
        app.logger.info(f"Has 'code_b64': {'code_b64' in body}")
        
        # Support both 'code' (direct) and 'code_b64' (base64-encoded from hook)
        code_content = body.get("code", "")
        if not code_content and body.get("code_b64"):
            import base64
            try:
                code_content = base64.b64decode(body["code_b64"]).decode('utf-8')
                app.logger.info(f"Successfully decoded base64, content length: {len(code_content)}")
            except Exception as b64_err:
                app.logger.error(f"Base64 decode error: {b64_err}")
                app.logger.error(f"code_b64 value (first 200 chars): {body['code_b64'][:200]}")
                return jsonify({"error": f"Failed to decode code_b64: {str(b64_err)}"}), 400
        
        file_path = body.get("path", "unspecified_file")
        review_instructions = body.get("review_instructions", "")

        if not code_content:
            return jsonify({"error": "Missing 'code' field"}), 400

        # --- Define Clear LLM Prompts ---
        system_prompt = (
            "You are a critical Code Review Bot for pre-commit validation. Focus ONLY on issues that would BREAK the code or introduce SEVERE security vulnerabilities:\n\n"
            "BLOCK ONLY for:\n"
            "- Syntax errors that prevent code from running\n"
            "- Hardcoded credentials/API keys/passwords in plain text\n"
            "- eval() or exec() on user input\n"
            "- SQL injection (raw string concatenation in queries)\n"
            "- Infinite loops with no break condition\n"
            "- Missing critical return statements that cause crashes\n\n"
            "IGNORE everything else including:\n"
            "- HTTP vs HTTPS (unless credentials are exposed)\n"
            "- Missing error handling\n"
            "- Performance issues\n"
            "- Best practices and style\n"
            "- Potential issues that might happen under edge cases\n"
            "- Type safety and validation\n\n"
            "Respond ONLY with a brief list of BREAKING issues. "
            "If no BREAKING issues are found, respond ONLY with the exact phrase: 'Review OK'."
        )
        
        user_prompt = f"Please review the code from file '{file_path}'. Specific instructions: {review_instructions or 'None'}\n\n```\n{code_content}\n```"
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        # --- Try Ollama First (Server/Cluster Deployment) ---
        ollama_result = call_ollama(messages, DEFAULT_OLLAMA_MODEL)
        
        if ollama_result["success"]:
            content = ollama_result["response"].strip()
            if "Review OK" in content:
                return jsonify({
                    "status": "OK", 
                    "source": "ollama", 
                    "model": DEFAULT_OLLAMA_MODEL,
                    "llm_info": "Reviewed using Ollama cluster"
                }), 200
            else:
                return jsonify({
                    "status": "FAILED", 
                    "issues": content.split('\n'), 
                    "source": "ollama",
                    "model": DEFAULT_OLLAMA_MODEL,
                    "llm_info": "Reviewed using Ollama cluster"
                }), 200
        
        # --- Fallback to Groq (Cloud API) ---
        app.logger.warning(f"Ollama unavailable for code review: {ollama_result['error']}, falling back to Groq")
        groq_result = call_groq(messages, DEFAULT_FALLBACK_MODEL)
        
        if not groq_result["success"]:
            return jsonify({
                "error": f"Both Ollama and Groq failed. Ollama: {ollama_result['error']}, Groq: {groq_result['error']}",
                "source": "none"
            }), 503

        content = groq_result["response"].strip()
        
        if "Review OK" in content:
            return jsonify({
                "status": "OK", 
                "source": "groq", 
                "model": DEFAULT_FALLBACK_MODEL,
                "llm_info": f"Reviewed using Groq (Ollama cluster unavailable: {ollama_result['error']})"
            }), 200
        else:
            return jsonify({
                "status": "FAILED", 
                "issues": content.split('\n'), 
                "source": "groq",
                "model": DEFAULT_FALLBACK_MODEL,
                "llm_info": f"Reviewed using Groq (Ollama cluster unavailable: {ollama_result['error']})"
            }), 200

    except Exception as e:
        app.logger.error(f"Error in /code-review: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/review-selection", methods=["POST"])
def review_selection_endpoint():
    """
    Manual code review endpoint for entire file with actionable fixes.
    Focuses ONLY on critical issues: security, breaking logic, bad practices.
    Returns structured fixes with line numbers and suggested replacements.
    """
    try:
        body = request.get_json(force=True)
        code_content = body.get("code", "")
        file_path = body.get("path", "file")

        if not code_content:
            return jsonify({"error": "No code provided"}), 400

        system_prompt = (
            "You are a critical Code Review Bot. Analyze code for ONLY truly critical issues:\n"
            "- Security vulnerabilities (eval, SQL injection, hardcoded secrets, unsafe deserialization)\n"
            "- Logic errors that prevent code from working (missing return, infinite loops, type mismatches)\n"
            "- Dangerous practices (mutable defaults, unsafe file operations, missing null checks on critical paths)\n\n"
            "IGNORE: minor style, naming, or performance optimizations.\n\n"
            "For each critical issue, provide:\n"
            "1. Line number (use exact line numbers from the code)\n"
            "2. Issue type (SECURITY, LOGIC_ERROR, or DANGEROUS_PRACTICE)\n"
            "3. Brief explanation (1 sentence max)\n"
            "4. Suggested fix (the corrected code)\n\n"
            "Format each fix as:\n"
            "LINE: <number>\n"
            "TYPE: <SECURITY|LOGIC_ERROR|DANGEROUS_PRACTICE>\n"
            "WHY: <one sentence explanation>\n"
            "FIX: <corrected code line(s)>\n\n"
            "If code is truly clean, respond ONLY with: 'REVIEW_OK'"
        )
        
        # Add line numbers to help the LLM identify lines
        lines = code_content.split('\n')
        numbered_code = '\n'.join(f"{i+1}: {line}" for i, line in enumerate(lines))
        
        user_prompt = f"Review this {file_path} file for critical issues:\n\n```\n{numbered_code}\n```"
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        # Try Ollama first (server deployment)
        ollama_result = call_ollama(messages, DEFAULT_OLLAMA_MODEL)
        
        if ollama_result["success"]:
            report_usage_to_model_manager(DEFAULT_OLLAMA_MODEL)
            content = ollama_result["response"].strip()
            if "REVIEW_OK" in content:
                return jsonify({
                    "status": "OK",
                    "source": "ollama",
                    "model": DEFAULT_OLLAMA_MODEL
                }), 200
            else:
                fixes = parse_fixes_from_response(content)
                return jsonify({
                    "status": "NEEDS_FIXES" if fixes else "OK",
                    "fixes": fixes,
                    "source": "ollama",
                    "model": DEFAULT_OLLAMA_MODEL
                }), 200
        
        # Fallback to Groq
        app.logger.warning(f"Ollama unavailable for manual review: {ollama_result['error']}, falling back to Groq")
        groq_result = call_groq(messages, DEFAULT_FALLBACK_MODEL)
        
        if not groq_result["success"]:
            return jsonify({
                "error": f"Both backends failed. Ollama: {ollama_result['error']}, Groq: {groq_result['error']}",
                "source": "none"
            }), 503

        content = groq_result["response"].strip()
        
        if "REVIEW_OK" in content:
            return jsonify({
                "status": "OK",
                "source": "groq",
                "model": DEFAULT_FALLBACK_MODEL
            }), 200
        else:
            fixes = parse_fixes_from_response(content)
            return jsonify({
                "status": "NEEDS_FIXES" if fixes else "OK",
                "fixes": fixes,
                "source": "groq",
                "model": DEFAULT_FALLBACK_MODEL
            }), 200

    except Exception as e:
        app.logger.error(f"Error in /review-selection: {e}")
        return jsonify({"error": str(e)}), 500

def parse_fixes_from_response(response: str) -> List[Dict]:
    """Parse structured fixes from LLM response.
    
    Expected format:
    LINE: <number>
    TYPE: <SECURITY|LOGIC_ERROR|DANGEROUS_PRACTICE>
    WHY: <explanation>
    FIX: <code>
    """
    fixes = []
    blocks = response.split('\n\n')
    
    for block in blocks:
        lines = block.strip().split('\n')
        fix = {}
        current_key = None
        fix_code_lines = []
        
        for line in lines:
            if line.startswith('LINE:'):
                try:
                    fix['line'] = int(line.replace('LINE:', '').strip())
                except:
                    pass
            elif line.startswith('TYPE:'):
                fix['type'] = line.replace('TYPE:', '').strip()
            elif line.startswith('WHY:'):
                fix['why'] = line.replace('WHY:', '').strip()
                current_key = 'why'
            elif line.startswith('FIX:'):
                fix_code_lines = [line.replace('FIX:', '').strip()]
                current_key = 'fix'
            elif current_key == 'fix' and line.strip():
                fix_code_lines.append(line.strip())
        
        if fix_code_lines:
            fix['fix'] = '\n'.join(fix_code_lines)
        
        if 'line' in fix and 'type' in fix and 'fix' in fix:
            fixes.append(fix)
    
    return fixes

def report_usage_to_model_manager(model_name: str, source: str = "ollama"):
        """
        Report model usage to the Model Manager for tracking/ranking.
        This is fire-and-forget - failures are logged but don't affect the response.
        """
        try:
            requests.post(
                f"{MODEL_MANAGER_URL}/api/usage/track",
                json={"model": model_name, "source": source},
                timeout=2  # Short timeout - don't delay user response
            )
        except Exception as e:
            app.logger.debug(f"Failed to report usage to model-manager: {e}")

@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint for Kubernetes probes."""
    return jsonify({"status": "healthy"}), 200

from hooks import hooks_bp
app.register_blueprint(hooks_bp)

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
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=OLLAMA_TIMEOUT)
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
                "models": [{"name": DEFAULT_FALLBACK_MODEL, "size": None, "parameter_size": None, "family": "qwen"}],
                "default": DEFAULT_FALLBACK_MODEL,
                "warning": "Using Qwen via Groq API (local Ollama unavailable)"
            })
    except Exception as e:
        # Fallback: return Groq as only option
        return jsonify({
            "source": "groq",
            "models": [{"name": DEFAULT_FALLBACK_MODEL, "size": None, "parameter_size": None, "family": "qwen"}],
            "default": DEFAULT_FALLBACK_MODEL,
            "warning": "Using Qwen via Groq API (local Ollama unavailable)"
        })
    

if __name__ == "__main__":
    # Run on all network interfaces for local and LAN access
    # Make port configurable to avoid conflicts; disable reloader on Windows
    port = int(os.getenv("PORT", os.getenv("BACKEND_PORT", "3000")))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug, use_reloader=False, threaded=True)