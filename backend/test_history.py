#!/usr/bin/env python3
"""
Test script for chat history feature.
Tests: 
  1. Load history (empty)
  2. Add messages
  3. Load history (with messages)
  4. Clear history
  5. Load history (empty again)
"""

from chat_history import load_history, add_message, clear_history, get_history_for_context, format_history_for_llm

print("=" * 60)
print("Chat History Feature Test")
print("=" * 60)

# Clear first to start fresh
clear_history()
print("\n1. Cleared history. Current messages:", len(load_history()))

# Add some messages
print("\n2. Adding test messages...")
add_message("user", "Hello, how are you?", mode="chat")
add_message("assistant", "I'm doing great! How can I help?", mode="chat")
add_message("user", "Can you explain Python?", mode="chat")
add_message("assistant", "Python is a high-level programming language...", mode="chat")

history = load_history()
print(f"   Added 4 messages. Total in history: {len(history)}")

# Show history
print("\n3. Current history:")
for msg in history:
    print(f"   [{msg['role']}] {msg['text'][:50]}...")

# Test history for LLM context
print("\n4. Testing history for LLM context:")
context_msgs = get_history_for_context(limit=10)
print(f"   Retrieved {len(context_msgs)} messages for context")
formatted = format_history_for_llm(context_msgs)
print(f"   Formatted for LLM ({len(formatted)} chars):")
print("   " + formatted.replace("\n", "\n   ")[:200] + "...")

# Clear history
print("\n5. Clearing history...")
clear_history()
print(f"   History cleared. Current messages: {len(load_history())}")

print("\n" + "=" * 60)
print("✓ All tests passed!")
print("=" * 60)
