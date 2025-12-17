"""
Check and setup GROQ_API_KEY for backend
"""
import os
from dotenv import load_dotenv

# Try to load from password.env
load_dotenv("password.env")

# Check if API key exists
api_key = os.getenv("GROQ_API_KEY")

if not api_key or api_key.strip() == "":
    print("\n" + "="*50)
    print("⚠️  GROQ_API_KEY not found!")
    print("="*50)
    print("\nTo use Groq fallback for code review, you need an API key.")
    print("\nOptions:")
    print("  1. Create 'password.env' file in backend/ folder:")
    print("     GROQ_API_KEY=your_api_key_here")
    print("\n  2. Set environment variable:")
    print("     $env:GROQ_API_KEY = \"your_api_key_here\"")
    print("\n  3. Get a free API key from: https://console.groq.com/")
    print("\n" + "="*50)
    
    response = input("\nDo you want to create password.env now? (y/n): ").lower().strip()
    
    if response == 'y':
        api_key = input("Enter your GROQ_API_KEY: ").strip()
        if api_key:
            with open("password.env", "w") as f:
                f.write(f"GROQ_API_KEY={api_key}\n")
            print("\n[OK] password.env created successfully!")
            print("[OK] Starting backend...\n")
        else:
            print("\n⚠️  No API key entered. Backend will start without Groq fallback.")
            print("⚠️  Code review will only work if Ollama cluster is available.\n")
            input("Press Enter to continue...")
    else:
        print("\n⚠️  Starting without Groq API key.")
        print("⚠️  Code review will only work if Ollama cluster is available.\n")
        input("Press Enter to continue...")
else:
    print("[OK] GROQ_API_KEY found")

# Exit successfully so app.py can start
import sys
sys.exit(0)
