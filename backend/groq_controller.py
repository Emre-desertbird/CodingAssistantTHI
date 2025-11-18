from flask import jsonify, request
from groq_service import GroqService

# ------------------------------------------------------------
# Groq Controller - HTTP Request Handler
# ------------------------------------------------------------
# Handles incoming HTTP requests for the Groq API integration.
# Implements the Controller layer of the Controller-Service pattern.
#
# Responsibilities:
# - Validate incoming request data
# - Handle HTTP status codes and error responses  
# - Coordinate with service layer for business logic
# - Format and return HTTP responses
# ------------------------------------------------------------


class GroqController:
    """
    Controller for handling Groq API chat requests.
    Processes POST requests to /groq endpoint and delegates to service layer.
    """

    def __init__(self):
        """Initialize controller with GroqService dependency."""
        self.groq_service = GroqService()

    def handle_chat_request(self):
        """
        Handle POST requests to /groq endpoint.
        Validates request data and delegates to service layer for processing.
        """
        try:
            # Extract user message from request body
            body = request.get_json(force=True)
            user_message = body.get("message", "").strip()

            if not user_message:
                return jsonify({"error": "Missing 'message' field"}), 400

            # Call service layer for business logic
            result = self.groq_service.get_chat_completion(user_message)
            return jsonify(result)

        except ValueError as e:
            # Handle client-side validation errors
            return jsonify({"error": str(e)}), 400
            
        except Exception as e:
            # Handle server-side errors
            return jsonify({"error": str(e)}), 500