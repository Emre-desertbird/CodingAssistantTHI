from flask import Blueprint, jsonify, request, current_app
import service

api_bp = Blueprint('api', __name__)

@api_bp.route("/chat", methods=["POST"])
def chat():
    """
    Primary endpoint for chat completion.
    Tries Ollama first, falls back to Groq if unavailable.
    """
    try:
        body = request.get_json(force=True)
        result, status_code = service.process_chat(body, current_app.logger)
        return jsonify(result), status_code
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@api_bp.route("/code-review", methods=["POST"])
def code_review_endpoint():
    """
    Dedicated endpoint for structured code review.
    Uses Ollama (server/cluster) first, falls back to Groq (cloud) if unavailable.
    """
    try:
        try:
            body = request.get_json(force=True)
        except Exception as json_err:
            current_app.logger.error(f"JSON parse error: {json_err}")
            raw_body = request.get_data(as_text=True)
            current_app.logger.error(f"Raw request body length: {len(raw_body)}")
            current_app.logger.error(f"Raw body (first 500 chars): {raw_body[:500]}")
            current_app.logger.error(f"Raw body repr: {repr(raw_body[:200])}")
            current_app.logger.error(f"Content-Type: {request.content_type}")
            return jsonify({"error": f"Invalid JSON: {str(json_err)}"}), 400
        
        result, status_code = service.process_code_review(body, current_app.logger)
        return jsonify(result), status_code

    except Exception as e:
        current_app.logger.error(f"Error in /code-review: {e}")
        return jsonify({"error": str(e)}), 500

@api_bp.route("/review-selection", methods=["POST"])
def review_selection_endpoint():
    """
    Manual code review endpoint for entire file with actionable fixes.
    Focuses ONLY on critical issues: security, breaking logic, bad practices.
    Returns structured fixes with line numbers and suggested replacements.
    """
    try:
        body = request.get_json(force=True)
        result, status_code = service.process_review_selection(body, current_app.logger)
        return jsonify(result), status_code

    except Exception as e:
        current_app.logger.error(f"Error in /review-selection: {e}")
        return jsonify({"error": str(e)}), 500

@api_bp.route("/ollama/status", methods=["GET"])
def ollama_status():
    """Check if Ollama is reachable and list available models."""
    result, status_code = service.get_ollama_status()
    return jsonify(result), status_code

@api_bp.route("/health", methods=["GET"])
def health():
    """Health check endpoint for Kubernetes probes."""
    return jsonify({"status": "healthy"}), 200


@api_bp.route("/models", methods=["GET"])
def list_models():
    """List all available models from Ollama (with Groq fallback in case of Ollama failure)."""
    result, status_code = service.get_models_list()
    return jsonify(result), status_code