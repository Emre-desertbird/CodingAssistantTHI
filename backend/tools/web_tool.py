import requests
from typing import Dict

class WebTool:
    """External tool for HTTP/web requests."""
    
    def __init__(self, timeout: int = 15):
        self.timeout = timeout
    
    def fetch(self, url: str, method: str = "GET") -> Dict:
        """Fetch content from URL."""
        if not url.startswith(("http://", "https://")):
            return {"error": "URL must start with http:// or https://"}
        
        try:
            if method.upper() == "GET":
                response = requests.get(url, timeout=self.timeout)
            else:
                response = requests.post(url, timeout=self.timeout)
            
            response.raise_for_status()
            
            content = response.text
            # Truncate very long responses
            if len(content) > 50000:
                content = content[:50000] + "\n...[truncated]"
            
            return {
                "content": content,
                "status_code": response.status_code,
                "content_type": response.headers.get("content-type", "unknown")
            }
            
        except requests.Timeout:
            return {"error": "Request timed out"}
        except Exception as e:
            return {"error": str(e)}