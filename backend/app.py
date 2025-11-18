import os
from flask import Flask, jsonify
from dotenv import load_dotenv

# ------------------------------------------------------------
# Flask Backend for Groq API Integration (Controller-Service Pattern)
# ------------------------------------------------------------
# This service uses the Controller-Service pattern to handle requests.
# The application factory creates a Flask app with the following endpoints:
#
# POST /groq - Process chat messages through Groq API
# GET  /health - Health check endpoint for service monitoring
#
# The application includes fallback error handling for controller initialization
# failures and proper environment variable configuration.
# ------------------------------------------------------------

# Load environment variables from password.env
load_dotenv("password.env")


def create_app():
    """
    Create and configure the Flask application using application factory pattern.
    Initializes controllers and registers routes with proper error handling.
    """
    app = Flask(__name__)
    
    try:
        # Import and initialize the Groq controller
        from groq_controller import GroqController
        
        # Initialize controller with service dependency injection
        groq_controller = GroqController()
        print("GroqController initialized successfully")

        # Register application routes
        @app.route("/groq", methods=["POST"])
        def groq_endpoint():
            """
            Handle POST requests to /groq.
            Forwards requests to GroqController for processing.
            """
            return groq_controller.handle_chat_request()

        @app.route("/health", methods=["GET"])
        def health_check():
            """
            Health check endpoint for service monitoring.
            Returns service status and version information.
            """
            return jsonify({
                "status": "healthy", 
                "service": "groq-api",
                "version": "1.0.0"
            })

    except ImportError as e:
        # Handle module import errors gracefully
        print(f"Import error: {e}")
        
        @app.route("/groq", methods=["POST"])
        def groq_fallback():
            return jsonify({
                "error": "Controller import failed",
                "message": "Check groq_controller.py file exists and is properly configured"
            }), 500
        
        @app.route("/health", methods=["GET"])
        def health_check_fallback():
            return jsonify({
                "status": "unhealthy", 
                "error": "Controller import failed"
            }), 500

    except Exception as e:
        # Handle any other initialization errors
        print(f"Error initializing controllers: {e}")
        
        @app.route("/groq", methods=["POST"])
        def groq_fallback():
            return jsonify({
                "error": "Controller initialization failed",
                "details": str(e)
            }), 500
        
        @app.route("/health", methods=["GET"])
        def health_check_fallback():
            return jsonify({
                "status": "unhealthy", 
                "error": "Controller initialization failed"
            }), 500

    return app


if __name__ == "__main__":
    # Run on all network interfaces for local and LAN access
    app = create_app()
    app.run(host="0.0.0.0", port=3000, debug=True)