import re
import requests
import os

# ------------------------------------------------------------
# Groq Service - Business Logic Layer
# ------------------------------------------------------------
# Implements the Service layer of the Controller-Service pattern.
# Handles business logic and external API communication with Groq.
#
# Responsibilities:
# - Manage Groq API communication
# - Handle data transformation and validation
# - Process API responses and clean content
# - Remove internal thinking tags from model responses
# ------------------------------------------------------------


class GroqService:
    """
    Service for interacting with the Groq Chat Completions API.
    Handles API communication, response processing, and content cleaning.
    """

    def __init__(self):
        """Initialize service with configuration from environment variables."""
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")

    def get_chat_completion(self, user_message):
        """
        Send user message to Groq API and return cleaned assistant response.
        
        Args:
            user_message: The user's input message to process
            
        Returns:
            Dictionary containing assistant's reply: {"response": "reply text"}
        """
        # Validate input message
        if not user_message or not user_message.strip():
            raise ValueError("Message cannot be empty")

        # Prepare Groq API request
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "qwen/qwen3-32b",
            "messages": [{"role": "user", "content": user_message.strip()}]
        }

        # Send request to Groq API
        response = requests.post(self.groq_url, headers=headers, json=data)

        # Handle HTTP errors from Groq
        if response.status_code != 200:
            raise Exception(f"Groq API error: {response.text}")

        result = response.json()

        # Extract assistant response safely
        if "choices" not in result or not result["choices"]:
            raise Exception("Unexpected response format from Groq API")

        content = result["choices"][0]["message"]["content"]
        # Remove internal <think> tags if present
        content = self._remove_think_tags(content)

        return {"response": content}

    def _remove_think_tags(self, content):
        """
        Remove internal <think> tags from the model response.
        Some models include internal reasoning that should not be displayed.
        """
        return re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()