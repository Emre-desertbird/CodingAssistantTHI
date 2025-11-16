import os, re, requests, time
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

# ------------------------------------------------------------
# Model Failover Configuration
# ------------------------------------------------------------
# PRIMARY_MODEL: main model used for normal operations
# BACKUP_MODEL: fallback model used when primary is unavailable
# ------------------------------------------------------------
PRIMARY_MODEL = "qwen/qwen3-32b"
BACKUP_MODEL = "llama-3.1-8b-instant"

# ------------------------------------------------------------
# Circuit Breaker Configuration
# ------------------------------------------------------------
# FAILURE_THRESHOLD:
#   Number of consecutive failures required to open the circuit.
#
# OPEN_DURATION:
#   Duration (seconds) the circuit remains open before allowing
#   a half-open test call to the primary model.
#
# State variables:
#   consecutive_failures: counts failures in closed/half-open state
#   circuit_open: True when primary model is disabled
#   circuit_open_until: timestamp until which primary stays blocked
# ------------------------------------------------------------
FAILURE_THRESHOLD = 3
OPEN_DURATION = 30

consecutive_failures = 0
circuit_open = False
circuit_open_until = 0


# ------------------------------------------------------------
# Helper Function: call_groq_api()
# ------------------------------------------------------------
# Sends a request to the Groq API using the specified model.
# Returns the raw HTTP response object for evaluation.
# A timeout is applied to avoid blocking too long.
# ------------------------------------------------------------
def call_groq_api(model_name, user_message):
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": model_name,
        "messages": [{"role": "user", "content": user_message}]
    }
    return requests.post(GROQ_URL, headers=headers, json=data, timeout=10)


# ------------------------------------------------------------
# Circuit Breaker State Management Helpers
# ------------------------------------------------------------
def mark_failure():
    """
    Registers a failure for the primary model.
    Opens the circuit if threshold is reached.
    """
    global consecutive_failures, circuit_open, circuit_open_until

    consecutive_failures += 1

    # If enough failures occur → open circuit
    if consecutive_failures >= FAILURE_THRESHOLD and not circuit_open:
        circuit_open = True
        circuit_open_until = time.time() + OPEN_DURATION


def mark_success():
    """
    Resets circuit breaker state on successful primary model response.
    """
    global consecutive_failures, circuit_open, circuit_open_until
    consecutive_failures = 0
    circuit_open = False
    circuit_open_until = 0


def circuit_allows_primary():
    """
    Determines whether the primary model may be used.
    Implements:
    - Closed state
    - Open state
    - Half-open test state
    """
    
    global circuit_open, circuit_open_until

    # Closed state → allowed
    if not circuit_open:
        return True

    # Open state but cooldown expired → half-open (allow single test attempt)
    if circuit_open and time.time() >= circuit_open_until:
        return True  # test call allowed

    # Still open → do not allow primary model calls
    return False


@app.route("/groq", methods=["POST"])
def groq_demo():
    """
    Handle POST requests to /groq.
    Includes:
    - Primary model call
    - Automatic failover to backup model
    - Circuit breaker to avoid repeated calls to failing primary model
    """
    try:
        # Extract user message
        body = request.get_json(force=True)
        user_message = body.get("message", "").strip()

        if not user_message:
            return jsonify({"error": "Missing 'message' field"}), 400

        # ------------------------------------------------------------
        # Decide whether primary model is allowed (circuit breaker)
        # ------------------------------------------------------------
        use_primary = circuit_allows_primary()

        if use_primary:
            # Attempt primary model request
            primary_response = call_groq_api(PRIMARY_MODEL, user_message)

            if primary_response.status_code == 200:
                # Success → reset circuit breaker
                mark_success()
                result = primary_response.json()

            else:
                # Primary failure → update circuit breaker state
                mark_failure()

                # Failover to backup model
                backup_response = call_groq_api(BACKUP_MODEL, user_message)

                if backup_response.status_code != 200:
                    return jsonify({
                        "error": "Both primary and backup models failed",
                        "primary_error": primary_response.text,
                        "backup_error": backup_response.text
                    }), 500

                result = backup_response.json()

        else:
            # ------------------------------------------------------------
            # Circuit OPEN → skip primary entirely, use backup directly
            # ------------------------------------------------------------
            backup_response = call_groq_api(BACKUP_MODEL, user_message)

            if backup_response.status_code != 200:
                return jsonify({
                    "error": "Backup model failed while circuit breaker was open",
                    "backup_error": backup_response.text
                }), 500

            result = backup_response.json()

        # ------------------------------------------------------------
        # Extract assistant response
        # ------------------------------------------------------------
        if "choices" not in result or not result["choices"]:
            return jsonify({"error": "Unexpected response format"}), 500

        content = result["choices"][0]["message"]["content"]
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()

        return jsonify({"response": content})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # Run on all network interfaces for local and LAN access
    app.run(host="0.0.0.0", port=3000, debug=True)
