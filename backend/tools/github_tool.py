import os
import requests
from typing import Dict, Optional

class GitHubTool:
    """External tool for GitHub API integration."""
    
    def __init__(self):
        self.api_key = os.getenv("GITHUB_TOKEN")
        self.base_url = "https://api.github.com"
    
    def _headers(self) -> Dict:
        """Get request headers."""
        headers = {"Accept": "application/vnd.github.v3+json"}
        if self.api_key:
            headers["Authorization"] = f"token {self.api_key}"
        return headers
    
    def list_repos(self, username: str) -> Dict:
        """List repositories for a GitHub user."""
        try:
            response = requests.get(
                f"{self.base_url}/users/{username}/repos",
                headers=self._headers(),
                timeout=10
            )
            response.raise_for_status()
            
            repos = response.json()
            return {
                "repos": [
                    {
                        "name": r["name"],
                        "description": r.get("description"),
                        "stars": r["stargazers_count"],
                        "language": r.get("language"),
                        "url": r["html_url"]
                    }
                    for r in repos
                ],
                "count": len(repos)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def get_repo_info(self, owner: str, repo: str) -> Dict:
        """Get detailed information about a repository."""
        try:
            response = requests.get(
                f"{self.base_url}/repos/{owner}/{repo}",
                headers=self._headers(),
                timeout=10
            )
            response.raise_for_status()
            
            r = response.json()
            return {
                "name": r["name"],
                "full_name": r["full_name"],
                "description": r.get("description"),
                "stars": r["stargazers_count"],
                "forks": r["forks_count"],
                "language": r.get("language"),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
                "url": r["html_url"]
            }
            
        except Exception as e:
            return {"error": str(e)}