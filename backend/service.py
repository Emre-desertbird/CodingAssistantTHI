import os, re, requests, json
import difflib
from dotenv import load_dotenv
from typing import Optional, Dict, List
from chat_history import format_history_for_llm

# ------------------------------------------------------------
# Service layer with Groq (Primary) integrating chat history.
# Ollama used for chat fallback; Groq used for code review.
# ------------------------------------------------------------

# Load environment variables from password.env
load_dotenv("password.env")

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

# Load model priorities from JSON config
def load_model_config() -> Dict:
    """Load model priorities from models.json config file."""
    try:
        config_path = os.path.join(os.path.dirname(__file__), "models.json")
        with open(config_path, 'r') as f:
            return json.load(f)
    except Exception as e:
        # Fallback to empty config if file doesn't exist
        return {"model_priorities": {"chat": [], "code-review": [], "get-suggestions": [], "code-summary": []}}

MODEL_CONFIG = load_model_config()

# Friendly display names for models
FRIENDLY_MODEL_NAMES = {
    "qwen2.5-coder:7b": "Qwen Coder 7B",
    "qwen2.5-coder:14b": "Qwen Coder 14B",
    "qwen/qwen3-32b": "Qwen 3",
    "codellama:7b-instruct": "Code Llama 7B",
    "mistral:7b": "Mistral 7B",
    "deepseek-coder:6.7b": "Deepseek Coder 7B",
    "llama-3.1-8b-instant": "Llama 3.1",
    "llama-3.2-90b-vision-preview": "Llama 3.2 Vision",
}

def get_friendly_model_name(technical_name: str) -> str:
    """Get user-friendly display name for a model."""
    return FRIENDLY_MODEL_NAMES.get(technical_name, technical_name)

def get_available_models() -> Dict[str, list]:
    """Fetch currently available models from Ollama."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=OLLAMA_TIMEOUT)
        if response.status_code == 200:
            models_data = response.json().get("models", [])
            return {m.get("name"): m for m in models_data}
        return {}
    except Exception:
        return {}

def model_matches_priority(available_model: str, priority_base: str) -> bool:
    """Check if an available model matches a priority model (flexible matching).
    
    Flexible matching supports:
    - Exact match: "qwen2.5-coder" matches "qwen2.5-coder:7b"
    - Version-agnostic: "qwen2.5" matches "qwen2.5:3b" or "qwen2.5-coder:7b"
    - Base name: "qwen" matches "qwen2.5", "qwen3", "qwen-coder"
    """
    # Exact match
    if available_model == priority_base:
        return True
    
    # Available model starts with priority (e.g., "qwen2.5-coder:7b" starts with "qwen2.5-coder")
    if available_model.startswith(priority_base):
        # Ensure it's a word boundary (not "qwen" matching "qwenabc")
        next_char_idx = len(priority_base)
        if next_char_idx >= len(available_model) or available_model[next_char_idx] in ':-':
            return True
    
    # Priority base starts with available (reverse, e.g., "qwen2.5" matches "qwen2.5-coder:3b")
    if priority_base.startswith(available_model):
        next_char_idx = len(available_model)
        if next_char_idx >= len(priority_base) or priority_base[next_char_idx] in ':-':
            return True
    
    return False

def select_best_model(feature: str = "chat", models_dict: Dict = None) -> str:
    """Select the best available model for a feature based on priority ranking.
    
    Uses flexible matching to handle model name variations and versions.
    
    Args:
        feature: Feature type (chat, code-review, get-suggestions, code-summary)
        models_dict: Optional dict of available models from Ollama
    
    Returns:
        Model name to use, or fallback to DEFAULT_OLLAMA_MODEL if none available
    """
    if models_dict is None:
        models_dict = get_available_models()
    
    if not models_dict:
        return DEFAULT_OLLAMA_MODEL
    
    # Get priority list for this feature from config
    priority_list = MODEL_CONFIG.get("model_priorities", {}).get(feature, [])
    
    if not priority_list:
        # Fallback for unknown features
        if models_dict:
            return list(models_dict.keys())[0]
        return DEFAULT_OLLAMA_MODEL
    
    # Check each priority in order
    for priority_base in priority_list:
        for available_model in models_dict.keys():
            if model_matches_priority(available_model, priority_base):
                return available_model
    
    # If no prioritized model found, try any available model
    if models_dict:
        return list(models_dict.keys())[0]
    
    # Last resort fallback
    return DEFAULT_OLLAMA_MODEL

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
        options: dict = {}
        if system_prompt and isinstance(system_prompt, dict):
            # Back-compat guard: some callers might accidentally pass options in system_prompt.
            options = system_prompt
            system_prompt = None

        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                **({"options": options} if options else {})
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
    
def call_groq(
    message: List[Dict[str, str]] | str,
    model: str = None,
    system_prompt: Optional[str] = None,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> dict:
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
        data: dict = {
            "model": model,
            "messages": messages
        }

        if temperature is not None:
            data["temperature"] = temperature
        if top_p is not None:
            data["top_p"] = top_p
        if max_tokens is not None:
            data["max_tokens"] = max_tokens
        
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

def process_chat(body: dict, logger) -> tuple[dict, int]:
    """
    Primary logic for chat completion.
    Tries Ollama first, falls back to Groq if unavailable.
    """
    # Extract user message from request body
    user_message = body.get("message", "").strip()
    model = body.get("model") 
    mode = body.get("mode", "chat")
    force_groq = body.get("force_groq", False) 

    # Auto-select best model if "auto" is specified
    if model == "auto":
        available_models = get_available_models()
        model = select_best_model(mode, available_models)
        logger.info(f"Auto-selected model '{model}' for mode '{mode}'")

    # Regeneration support (extension can send these fields)
    is_regenerate = bool(body.get("regenerate")) or (int(body.get("retryCount") or 0) > 0)
    retry_count = int(body.get("retryCount") or 0)
    previous_response = (body.get("previousResponse") or "").strip()

    if not user_message:
        return {"error": "Missing 'message' field"}, 400

    def _extract_message_text(m: dict) -> str:
        if not isinstance(m, dict):
            return ""
        return (m.get("text") or m.get("content") or "").strip()

    def _coerce_history(history: list) -> List[Dict[str, str]]:
        out: List[Dict[str, str]] = []
        for m in history:
            if not isinstance(m, dict):
                continue
            role = m.get("role")
            if role not in ("user", "assistant", "system"):
                continue
            content = _extract_message_text(m)
            if not content:
                continue
            out.append({"role": role, "content": content})
        return out

    def _normalize(s: str) -> str:
        s = (s or "").strip()
        s = re.sub(r"\s+", " ", s)
        return s

    def _similarity(a: str, b: str) -> float:
        a_n = _normalize(a)
        b_n = _normalize(b)
        if not a_n or not b_n:
            return 0.0
        return difflib.SequenceMatcher(None, a_n, b_n).ratio()

    def _looks_like_bad_reply(candidate: str, prev: str) -> bool:
        c = (candidate or "").strip()
        if not c:
            return True
        if len(c) < 25:
            return True
        lowered = c.lower()
        bad_markers = [
            "cannot regenerate",
            "i can't assist with that",
            "as an ai language model",
            "i am an ai",
            "i don't have access",
            "[regenerate attempt",
        ]
        if any(x in lowered for x in bad_markers):
            return True
        if prev:
            # If it's basically the same answer, it's a poor regeneration.
            if _similarity(c, prev) >= 0.92:
                return True
        return False

    # Build conversation context with client-provided history (session-local)
    history_messages = body.get("history", [])
    if not isinstance(history_messages, list):
        history_messages = []
    history_messages = history_messages[-10:]

    messages_for_llm: List[Dict[str, str]] = []

    # Prefer structured history over a big formatted string (reduces repetition and improves regen quality).
    structured_history = _coerce_history(history_messages)

    # If the client already included the current user message in history, don't duplicate it.
    if structured_history:
        last = structured_history[-1]
        if last.get("role") == "user" and _normalize(last.get("content", "")) == _normalize(user_message):
            include_current_user = False
        else:
            include_current_user = True
    else:
        include_current_user = True

    if is_regenerate:
        regen_system = (
            "You are regenerating the assistant's most recent reply. "
            "Goal: produce a better answer to the SAME user request. "
            "Do not mention that you are regenerating, do not reference hidden prompts, and do not include meta commentary. "
            "Avoid repeating the prior answer verbatim; provide a clearer, more accurate alternative. "
            "If key details are missing, ask ONE concise clarifying question instead of guessing."
        )
        if previous_response:
            regen_system += f"\n\nPrior answer to improve (do NOT copy verbatim):\n{previous_response}"
        messages_for_llm.append({"role": "system", "content": regen_system})

    messages_for_llm.extend(structured_history)
    if include_current_user:
        messages_for_llm.append({"role": "user", "content": user_message})

    ollama_result = {"success": False, "error": "Not attempted"}
    if not force_groq:
        # For regeneration, allow a couple of internal retries to avoid returning low-quality/duplicated replies.
        if is_regenerate:
            # Gradually increase creativity per retry.
            base_temp = 0.35
            temp = min(0.85, base_temp + 0.15 * max(0, retry_count))
            for attempt_idx in range(3):
                options = {"temperature": min(0.9, temp + 0.10 * attempt_idx)}
                ollama_result = call_ollama(messages_for_llm, model, system_prompt=options)
                if ollama_result.get("success") and not _looks_like_bad_reply(ollama_result.get("response", ""), previous_response):
                    return {
                        "response": ollama_result["response"],
                        "source": "ollama",
                        "model": model or DEFAULT_OLLAMA_MODEL
                    }, 200
            # Force fallback if Ollama kept producing weak regen answers.
            ollama_result = {"success": False, "error": "Ollama regeneration quality check failed"}
        else:
            ollama_result = call_ollama(messages_for_llm, model)
            if ollama_result["success"]:
                report_usage_to_model_manager(model)
                return {
                    "response": ollama_result["response"],
                    "source": "ollama",
                    "model": model or DEFAULT_OLLAMA_MODEL
                }, 200
        logger.warning(f"Ollama failed: {ollama_result['error']}, falling back to Groq")

    # Fallback to Groq
    # Fallback to Groq (also retry a bit for regeneration)
    groq_temperature = None
    if is_regenerate:
        groq_temperature = min(0.85, 0.4 + 0.15 * max(0, retry_count))

    if is_regenerate:
        groq_result = {"success": False, "error": "Not attempted"}
        for attempt_idx in range(3):
            groq_result = call_groq(
                messages_for_llm,
                DEFAULT_FALLBACK_MODEL,
                temperature=min(0.95, (groq_temperature or 0.6) + 0.10 * attempt_idx),
                top_p=0.9,
            )
            if groq_result.get("success") and not _looks_like_bad_reply(groq_result.get("response", ""), previous_response):
                return {
                    "response": groq_result["response"],
                    "source": "groq",
                    "model": DEFAULT_FALLBACK_MODEL,
                    "fallback_reason": ollama_result.get("error") if not force_groq else "forced"
                }, 200
    else:
        groq_result = call_groq(messages_for_llm, DEFAULT_FALLBACK_MODEL)
        if groq_result["success"]:
            return {
                "response": groq_result["response"],
                "source": "groq",
                "model": DEFAULT_FALLBACK_MODEL,
                "fallback_reason": ollama_result.get("error") if not force_groq else "forced"
            }, 200
    
    # Both failed
    return {
        "error": "Both Ollama and Groq failed",
        "ollama_error": ollama_result.get("error") if not force_groq else None,
        "groq_error": groq_result["error"]
    }, 503

def process_code_review(body: dict, logger) -> tuple[dict, int]:
    """
    Dedicated logic for structured code review.
    Uses Ollama (server/cluster) first, falls back to Groq (cloud) if unavailable.
    """
    logger.info(f"Received body keys: {list(body.keys())}")
    logger.info(f"Has 'code_b64': {'code_b64' in body}")
    
    # Support both 'code' (direct) and 'code_b64' (base64-encoded from hook)
    code_content = body.get("code", "")
    if not code_content and body.get("code_b64"):
        import base64
        try:
            code_content = base64.b64decode(body["code_b64"]).decode('utf-8')
            logger.info(f"Successfully decoded base64, content length: {len(code_content)}")
        except Exception as b64_err:
            logger.error(f"Base64 decode error: {b64_err}")
            logger.error(f"code_b64 value (first 200 chars): {body['code_b64'][:200]}")
            return {"error": f"Failed to decode code_b64: {str(b64_err)}"}, 400
    
    file_path = body.get("path", "unspecified_file")
    review_instructions = body.get("review_instructions", "")

    if not code_content:
        return {"error": "Missing 'code' field"}, 400
    
    # Handle large code submissions - truncate if necessary
    MAX_CODE_LENGTH = 15000  # ~4000 tokens
    original_length = len(code_content)
    if original_length > MAX_CODE_LENGTH:
        logger.warning(f"Code too long ({original_length} chars), truncating to {MAX_CODE_LENGTH}")
        code_content = code_content[:MAX_CODE_LENGTH]
        review_instructions += f" [Note: Code truncated from {original_length} to {MAX_CODE_LENGTH} characters. Focus on the visible portion.]"  

    # --- Define Clear LLM Prompts ---
    system_prompt = (
        "You are a critical Code Review Bot for pre-commit validation. Your ONLY job is to catch code that will IMMEDIATELY BREAK on execution or create SEVERE security risks.\n\n"
        "BLOCK COMMIT ONLY for these CRITICAL issues:\n"
        "1. SYNTAX ERRORS: Code that will not parse/compile (missing brackets, unclosed strings, invalid syntax)\n"
        "2. HARDCODED SECRETS: Plain-text passwords, API keys, tokens in code (NOT references to env vars like os.getenv('KEY'))\n"
        "3. CODE INJECTION: eval()/exec() with user input, SQL injection via string concatenation with user data\n"
        "4. INFINITE LOOPS: while True with no break/return, recursion with no base case\n"
        "5. GUARANTEED CRASHES: Dereferencing None/null without checks, division by zero, accessing undefined variables\n\n"
        "IGNORE and ALLOW commit for:\n"
        "- Style files (CSS, HTML, markup) - these are NOT executable code\n"
        "- Config references (GROQ_API_KEY=os.getenv(...) is OK)\n"
        "- Missing error handling or type hints\n"
        "- Performance or optimization suggestions\n"
        "- Code quality, naming, documentation\n"
        "- Potential bugs that require specific conditions\n"
        "- Any 'could', 'should', 'might' warnings\n\n"
        "RESPONSE FORMAT - YOU MUST FOLLOW THIS EXACTLY:\n"
        "If code is safe to commit: Reply with ONLY these exact words: 'Review OK'\n"
        "If critical issues found: Reply with:\n"
        "CRITICAL_ISSUE\n"
        "ISSUE: [one-line description]\n"
        "LOCATION: [line number or section]\n"
        "FIX: [concrete fix, including code if applicable]\n\n"
        "Use 'CRITICAL_ISSUE' marker for each separate issue.\n"
        "Be VERY conservative: when in doubt, respond 'Review OK'."
    )
    
    user_prompt = f"Please review the code from file '{file_path}'. Specific instructions: {review_instructions or 'None'}\n\n```\n{code_content}\n```"
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    # Auto-select best model for code review if available
    available_models = get_available_models()
    selected_model = select_best_model("code-review", available_models)

    # --- Try Ollama First (Server/Cluster Deployment) ---
    ollama_result = call_ollama(messages, selected_model)
    
    if ollama_result["success"]:
        report_usage_to_model_manager(selected_model)
        content = ollama_result["response"].strip()
        # Check for explicit markers - if neither is present, assume OK (LLM might have given generic response)
        if "Review OK" in content or "REVIEW_OK" in content.upper():
            return {
                "status": "OK", 
                "source": "ollama", 
                "model": selected_model,
                "llm_info": f"Reviewed using {selected_model} (auto-selected for code review)"
            }, 200
        elif "CRITICAL_ISSUE" in content.upper():
            # Parse structured issues
            issues = [line for line in content.split('\n') if line.strip()]
            return {
                "status": "FAILED", 
                "issues": issues, 
                "source": "ollama",
                "model": selected_model,
                "llm_info": f"Reviewed using {selected_model} (auto-selected for code review)"
            }, 200
        else:
            # Ambiguous response - allow commit (conservative approach)
            return {
                "status": "OK", 
                "source": "ollama", 
                "model": selected_model,
                "llm_info": f"Reviewed using {selected_model} (auto-selected for code review)"
            }, 200
    
    # --- Fallback to Groq (Cloud API) ---
    logger.warning(f"Ollama unavailable for code review: {ollama_result['error']}, falling back to Groq")
    groq_result = call_groq(messages, DEFAULT_FALLBACK_MODEL)
    
    if not groq_result["success"]:
        return {
            "error": f"Both Ollama and Groq failed. Ollama: {ollama_result['error']}, Groq: {groq_result['error']}",
            "source": "none"
        }, 503

    content = groq_result["response"].strip()
    
    # Check for explicit markers
    if "Review OK" in content or "REVIEW_OK" in content.upper():
        return {
            "status": "OK", 
            "source": "groq", 
            "model": DEFAULT_FALLBACK_MODEL,
            "llm_info": f"Reviewed using Groq (Ollama cluster unavailable: {ollama_result['error']})"
        }, 200
    elif "CRITICAL_ISSUE" in content.upper():
        issues = [line for line in content.split('\n') if line.strip()]
        return {
            "status": "FAILED", 
            "issues": content.split('\n'), 
            "source": "groq",
            "model": DEFAULT_FALLBACK_MODEL,
            "llm_info": f"Reviewed using Groq (Ollama cluster unavailable: {ollama_result['error']})"
        }, 200

def process_review_selection(body: dict, logger) -> tuple[dict, int]:
    """
    Manual code review logic for entire file with actionable fixes.
    Focuses ONLY on critical issues: security, breaking logic, bad practices.
    Returns structured fixes with line numbers and suggested replacements.
    """
    code_content = body.get("code", "")
    file_path = body.get("path", "file")

    if not code_content:
        return {"error": "No code provided"}, 400

    system_prompt = (
        "You are a critical Code Review Bot. Analyze code for ONLY truly critical issues:\n"
        "- Security vulnerabilities (eval, SQL injection, hardcoded secrets, unsafe deserialization)\n"
        "- Logic errors that prevent code from working (missing return, infinite loops, type mismatches)\n"
        "- Dangerous practices (mutable defaults, unsafe file operations, missing null checks on critical paths)\n\n"
        "IGNORE: minor style, naming, or performance optimizations.\n\n"
        "For each critical issue, provide:\n"
        "1. Exact line number from the numbered code\n"
        "2. Issue type (SECURITY, LOGIC_ERROR, or DANGEROUS_PRACTICE)\n"
        "3. Brief explanation (1 sentence max)\n"
        "4. Complete replacement line WITH EXACT ORIGINAL INDENTATION and VALID SYNTAX\n\n"
        "CRITICAL RULES FOR FIXES:\n"
        "- Look at the numbered code and COUNT the exact spaces/tabs at the start of the line\n"
        "- Your FIX must start with THE EXACT SAME number of spaces/tabs\n"
        "- Example: Original line '14:     return result' has 4 spaces, so fix MUST be '    return corrected_result'\n"
        "- DO NOT add or remove any leading whitespace from the original line\n"
        "- The fix is a direct line replacement - it must match the original indentation perfectly\n"
        "- VERIFY your fix has valid syntax for the language (Python, JS, etc.)\n"
        "- Do NOT introduce syntax errors (missing colons, brackets, quotes, etc.)\n"
        "- Test your fix mentally: would it parse correctly?\n\n"
        "Format each fix EXACTLY as:\n"
        "LINE: <number>\n"
        "TYPE: <SECURITY|LOGIC_ERROR|DANGEROUS_PRACTICE>\n"
        "WHY: <one sentence explanation>\n"
        "FIX: <complete line with exact indentation and valid syntax>\n\n"
        "IMPORTANT: After 'FIX:' put a space and then the COMPLETE line including leading spaces.\n"
        "Example: 'FIX:     return result' (note the 4 spaces after the colon and space)\n\n"
        "If no critical issues are found, respond with: 'REVIEW_OK'."
    )
    
    # Add line numbers to help the LLM identify lines
    lines = code_content.split('\n')
    numbered_code = '\n'.join(f"{i+1}: {line}" for i, line in enumerate(lines))
    
    user_prompt = f"Review this {file_path} file for critical issues:\n\n```\n{numbered_code}\n```"
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    # Get available models and auto-select best one for code review
    available_models = get_available_models()
    selected_model = select_best_model("code-review", available_models)
    
    # Try Ollama first (server deployment)
    ollama_result = call_ollama(messages, selected_model)
    
    if ollama_result["success"]:
        report_usage_to_model_manager(selected_model)
        content = ollama_result["response"].strip()
        if "REVIEW_OK" in content:
            return {
                "status": "OK",
                "source": "ollama",
                "model": selected_model,
                "llm_info": f"Reviewed using {selected_model} (auto-selected for code review)"
            }, 200
        else:
            fixes = parse_fixes_from_response(content, lines)
            return {
                "status": "NEEDS_FIXES" if fixes else "OK",
                "fixes": fixes,
                "source": "ollama",
                "model": selected_model,
                "llm_info": f"Reviewed using {selected_model} (auto-selected for code review)"
            }, 200
    
    # Fallback to Groq
    logger.warning(f"Ollama unavailable for manual review: {ollama_result['error']}, falling back to Groq")
    groq_result = call_groq(messages, DEFAULT_FALLBACK_MODEL)
    
    if not groq_result["success"]:
        return {
            "error": f"Both backends failed. Ollama: {ollama_result['error']}, Groq: {groq_result['error']}",
            "source": "none"
        }, 503

    content = groq_result["response"].strip()
    
    if "REVIEW_OK" in content:
        return {
            "status": "OK",
            "source": "groq",
            "model": DEFAULT_FALLBACK_MODEL,
            "llm_info": "Reviewed using Groq fallback (Ollama unavailable)"
        }, 200
    else:
        fixes = parse_fixes_from_response(content, lines)
        return {
            "status": "NEEDS_FIXES" if fixes else "OK",
            "fixes": fixes,
            "source": "groq",
            "model": DEFAULT_FALLBACK_MODEL,
            "llm_info": "Reviewed using Groq fallback (Ollama unavailable)"
        }, 200

def parse_fixes_from_response(response: str, original_lines: List[str]) -> List[Dict]:
    """Parse structured fixes from LLM response and ensure proper indentation.
    
    Expected format per fix:
    LINE: <number>
    TYPE: <SECURITY|LOGIC_ERROR|DANGEROUS_PRACTICE>
    WHY: <explanation>
    FIX: <complete line with exact indentation>
    
    Args:
        response: LLM response text
        original_lines: Original code split by lines (for indentation validation)
    """
    fixes = []
    blocks = response.split('\n\n')
    
    for block in blocks:
        block_lines = block.strip().split('\n')
        fix = {}
        fix_code = None
        
        for i, line in enumerate(block_lines):
            stripped = line.strip()
            
            if stripped.startswith('LINE:'):
                try:
                    fix['line'] = int(stripped.replace('LINE:', '').strip())
                except ValueError:
                    continue
                    
            elif stripped.startswith('TYPE:'):
                fix['type'] = stripped.replace('TYPE:', '').strip()
                
            elif stripped.startswith('WHY:'):
                fix['why'] = stripped.replace('WHY:', '').strip()
                
            elif line.startswith('FIX:'):
                # Extract everything after "FIX: " - DO NOT strip leading whitespace
                # Split by 'FIX:' and take everything after it
                parts = line.split('FIX:', 1)
                if len(parts) == 2:
                    # Remove only the single space after "FIX:" if present, keep all other whitespace
                    fix_code = parts[1]
                    if fix_code.startswith(' '):
                        fix_code = fix_code[1:]  # Remove the single space after colon
                else:
                    fix_code = ''
        
        # Validate and ensure proper indentation
        if 'line' in fix and 'type' in fix and fix_code is not None:
            line_num = fix['line']
            
            # Validate line number is in range
            if 1 <= line_num <= len(original_lines):
                original_line = original_lines[line_num - 1]
                
                # Extract original indentation (leading whitespace)
                original_indent_len = len(original_line) - len(original_line.lstrip())
                original_indent = original_line[:original_indent_len]
                
                # Check if fix has any indentation
                fix_stripped = fix_code.lstrip()
                fix_indent_len = len(fix_code) - len(fix_stripped)
                
                # If LLM provided correct indentation, use it; otherwise add original indentation
                if fix_indent_len == original_indent_len:
                    # LLM got it right
                    final_fix = fix_code
                elif fix_indent_len == 0 and original_indent_len > 0:
                    # LLM forgot indentation, add original
                    final_fix = original_indent + fix_stripped
                else:
                    # LLM provided wrong indentation, replace with original
                    final_fix = original_indent + fix_stripped
                
                # Basic syntax validation for Python
                if not validate_fix_syntax(final_fix.strip()):
                    # Skip this fix if it has obvious syntax errors
                    continue
                
                fix['fix'] = final_fix
                fixes.append(fix)
    
    return fixes

def validate_fix_syntax(code_line: str) -> bool:
    """Basic syntax validation to catch obvious errors in fixes.
    
    Returns True if the line appears syntactically valid, False otherwise.
    """
    if not code_line:
        return False
    
    # Check for common syntax errors
    # Unmatched brackets/parens/braces
    if code_line.count('(') != code_line.count(')'):
        return False
    if code_line.count('[') != code_line.count(']'):
        return False
    if code_line.count('{') != code_line.count('}'):
        return False
    
    # Check for unmatched quotes (basic check)
    single_quotes = code_line.count("'") - code_line.count("\\\\'")
    double_quotes = code_line.count('"') - code_line.count('\\\\"')
    if single_quotes % 2 != 0 or double_quotes % 2 != 0:
        return False
    
    # Python-specific: statements that should end with colon
    stripped = code_line.strip()
    colon_keywords = ['if ', 'elif ', 'else:', 'for ', 'while ', 'def ', 'class ', 'try:', 'except', 'finally:', 'with ']
    for keyword in colon_keywords:
        if stripped.startswith(keyword):
            # Should end with colon (unless it's a one-liner or already has colon mid-statement)
            if not ':' in stripped:
                return False
    
    # Check for common incomplete statements
    if stripped.endswith('=') or stripped.endswith(','):
        return False
    
    return True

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
        pass

def get_ollama_status() -> tuple[dict, int]:
    """Check if Ollama is reachable and list available models."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            model_names = [m.get("name") for m in models]
            return {"status": "available", "models": model_names, "url": OLLAMA_URL}, 200
        else:
            return {"status": "error", "message": f"Status code: {response.status_code}"}, 503
    except Exception as e:
        return {"status": "unavailable", "error": str(e)}, 503

def get_models_list() -> tuple[dict, int]:
    """List all available models from Ollama (with Groq fallback in case of Ollama failure)."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=OLLAMA_TIMEOUT)
        if response.status_code == 200:
            models_data = response.json().get("models", [])
            models = []
            for m in models_data:
                model_name = m.get("name")
                models.append({
                    "name": model_name,
                    "displayName": get_friendly_model_name(model_name),
                    "size": m.get("size"),
                    "parameter_size": m.get("details", {}).get("parameter_size"),
                    "family": m.get("details", {}).get("family")
                })
            return {
                "source": "ollama",
                "models": models,
                "default": DEFAULT_OLLAMA_MODEL
            }, 200
        else:
            # Fallback: return Groq as only option
            return {
                "source": "groq",
                "models": [{
                    "name": DEFAULT_FALLBACK_MODEL,
                    "displayName": get_friendly_model_name(DEFAULT_FALLBACK_MODEL),
                    "size": None,
                    "parameter_size": None,
                    "family": "qwen"
                }],
                "default": DEFAULT_FALLBACK_MODEL,
                "warning": "Using Qwen via Groq API (local Ollama unavailable)"
            }, 200
    except Exception as e:
        # Fallback: return Groq as only option
        return {
            "source": "groq",
            "models": [{
                "name": DEFAULT_FALLBACK_MODEL,
                "displayName": get_friendly_model_name(DEFAULT_FALLBACK_MODEL),
                "size": None,
                "parameter_size": None,
                "family": "qwen"
            }],
            "default": DEFAULT_FALLBACK_MODEL,
            "warning": "Using Qwen via Groq API (local Ollama unavailable)"
        }, 200