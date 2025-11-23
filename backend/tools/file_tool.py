import os
import json
from typing import Dict, List

class FileTool:
    """External tool for local filesystem operations."""
    
    def __init__(self, base_path: str = "."):
        self.base_path = base_path
    
    def _safe_path(self, filepath: str) -> str:
        """Prevent directory traversal attacks."""
        if ".." in filepath:
            raise ValueError("Directory traversal not allowed")
        return os.path.join(self.base_path, filepath)
    
    def read(self, filepath: str) -> Dict:
        """Read file content."""
        try:
            safe_path = self._safe_path(filepath)
            with open(safe_path, "r", encoding="utf-8") as f:
                content = f.read()
            return {"content": content, "size": len(content)}
        except FileNotFoundError:
            return {"error": f"File not found: {filepath}"}
        except Exception as e:
            return {"error": str(e)}
    
    def write(self, filepath: str, content: str, mode: str = "write") -> Dict:
        """Write content to file."""
        try:
            safe_path = self._safe_path(filepath)
            file_mode = "w" if mode == "write" else "a"
            
            with open(safe_path, file_mode, encoding="utf-8") as f:
                f.write(content)
            
            return {"success": True, "bytes_written": len(content)}
        except Exception as e:
            return {"error": str(e)}
    
    def list_dir(self, path: str = ".") -> Dict:
        """List directory contents."""
        try:
            safe_path = self._safe_path(path)
            entries = []
            
            for entry in os.listdir(safe_path):
                full_path = os.path.join(safe_path, entry)
                entries.append({
                    "name": entry,
                    "type": "directory" if os.path.isdir(full_path) else "file",
                    "size": os.path.getsize(full_path) if os.path.isfile(full_path) else None
                })
            
            return {"entries": entries, "count": len(entries)}
        except Exception as e:
            return {"error": str(e)}