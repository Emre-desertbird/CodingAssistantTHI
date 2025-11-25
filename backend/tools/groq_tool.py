import os
import re
import requests
from typing import Dict, Optional

class GroqTool:
    """External tool for Groq LLM API integration."""
    
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        self.default_model = os.getenv("GROQ_MODEL", "qwen/qwen3-32b")
        self.coder_model = os.getenv("GROQ_CODER_MODEL", "llama-3.1-8b-instant")
    
    def health_check(self) -> Dict:
        """
        Check if Groq API is healthy and accessible.
        
        Returns:
            Dict with health status
        """
        if not self.api_key:
            return {"healthy": False, "error": "GROQ_API_KEY not configured"}
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            data = {
                "model": self.default_model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1
            }
            
            response = requests.post(
                self.base_url,
                headers=headers,
                json=data,
                timeout=10
            )
            response.raise_for_status()
            
            return {"healthy": True, "message": "API is healthy!"}
        except Exception as e:
            return {"healthy": False, "error": str(e)}
    
    def chat(self, message: str, model: Optional[str] = None) -> Dict:
        """
        Send message to Groq API.
        
        Args:
            message: User message
            model: Optional model override
            
        Returns:
            Dict with response content
        """
        if not self.api_key:
            return {"error": "GROQ_API_KEY not configured"}
        
        if not message or not message.strip():
            return {"error": "Message cannot be empty"}
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": model or self.default_model,
            "messages": [{"role": "user", "content": message.strip()}]
        }
        
        try:
            response = requests.post(
                self.base_url,
                headers=headers,
                json=data,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            
            # Remove think tags
            content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
            
            return {"response": content}
            
        except requests.Timeout:
            return {"error": "Request timed out"}
        except Exception as e:
            return {"error": str(e)}
        
    def suggestion(self, code: str, context: str = None, task: str = "improve") -> dict:
        """
        Use Groq to generate code suggestions.
        """
        import requests

        prompts = {
            "improve": f"Improve this code:\n\n```\n{code}\n```\n\nProvide improved version with explanations.",
            "debug": f"Find and fix bugs:\n\n```\n{code}\n```\n\nExplain the issues.",
            "explain": f"Explain this code:\n\n```\n{code}\n```",
            "complete": f"Complete this code:\n\n```\n{code}\n```",
            "optimize": f"Optimize for performance:\n\n```\n{code}\n```",
            "refactor": f"Refactor following best practices:\n\n```\n{code}\n```"
        }

        prompt = prompts.get(task, prompts["improve"])

        if context:
            prompt = f"Context: {context}\n\n{prompt}"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        data = {
            "model": self.coder_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 2000
        }

        try:
            response = requests.post(
                self.base_url,
                headers=headers,
                json=data,
                timeout=45
            )
            response.raise_for_status()

            result = response.json()
            suggestion = result["choices"][0]["message"]["content"]

            return {
                "suggestion": suggestion,
                "task": task,
                "model": self.coder_model
            }

        except requests.Timeout:
            return {"error": "Request timed out"}
        except Exception as e:
            return {"error": str(e)}