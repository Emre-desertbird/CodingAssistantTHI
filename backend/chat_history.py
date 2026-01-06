import json
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# History file location
HISTORY_DIR = Path(__file__).parent / "chat_history"
HISTORY_FILE = HISTORY_DIR / "chat_history.json"


def ensure_history_dir():
    """Ensure the chat_history directory exists."""
    HISTORY_DIR.mkdir(exist_ok=True)


def load_history() -> List[Dict[str, Any]]:
    """
    Load chat history from JSON file.
    Returns an empty list if file doesn't exist.
    """
    ensure_history_dir()
    
    if not HISTORY_FILE.exists():
        return []
    
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        print(f"Error loading history: {e}")
        return []


def save_history(messages: List[Dict[str, Any]]):
    """
    Save chat history to JSON file.
    """
    ensure_history_dir()
    
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(messages, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving history: {e}")


def add_message(role: str, text: str, mode: str = "chat", ts: int = None):
    """
    Add a single message to the history.
    
    Args:
        role: 'user' or 'assistant'
        text: The message text
        mode: The mode ('chat', 'get-suggestions', 'code-summary', etc.)
        ts: Timestamp (defaults to current time)
    """
    if ts is None:
        ts = int(datetime.now().timestamp() * 1000)
    
    history = load_history()
    
    message = {
        "id": f"{role}-{ts}",
        "role": role,
        "text": text,
        "ts": ts,
        "mode": mode,
    }
    
    history.append(message)
    save_history(history)
    
    return message


def clear_history():
    """
    Clear all chat history.
    """
    ensure_history_dir()
    
    try:
        if HISTORY_FILE.exists():
            HISTORY_FILE.unlink()
    except Exception as e:
        print(f"Error clearing history: {e}")


def get_history_for_context(limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get the last N messages from history for LLM context.
    This includes both user and assistant messages to provide conversational context.
    
    Args:
        limit: Number of messages to return (default: 10)
    
    Returns:
        List of recent messages (sorted oldest to newest for LLM)
    """
    history = load_history()
    return history[-limit:] if history else []


def format_history_for_llm(messages: List[Dict[str, Any]]) -> str:
    """
    Format history messages into a string for LLM context.
    
    Args:
        messages: List of message dicts
    
    Returns:
        Formatted string for including in LLM prompt
    """
    if not messages:
        return ""
    
    formatted = "Previous conversation context:\n"
    formatted += "=" * 50 + "\n"
    
    for msg in messages:
        role = msg.get("role", "unknown").capitalize()
        # Handle both 'text' (from frontend) and 'content' (standard) fields
        text = msg.get("text", "") or msg.get("content", "")
        formatted += f"{role}: {text}\n"
    
    formatted += "=" * 50 + "\n\n"
    
    return formatted
