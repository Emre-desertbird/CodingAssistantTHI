### THI Coding Assistant (CAT) Backend

A simple Flask backend that connects to the Groq API to send and receive chat completions. 
Includes a test script for local verification.
---
# File Structure
app.py              # Flask server with Groq endpoint
test_request.py     # Simple test client to send a message
requirements.txt    # Python dependencies
password.env        # Contains your GROQ_API_KEY

### Develop
From the repository root, the backend lives in the `backend/` folder.
 
1) Create + activate virtual environment
```
cd backend
python -m venv venv
venv\Scripts\activate (on Windows)
source venv/bin/activate (on Linux/macOS)
```

2) Create a password.env file in the same directory:
```
GROQ_API_KEY=your_groq_api_key_here
```

3) Install deps
```
pip install -r requirements.txt
```

4) Run the backend server
```
python app.py
```

5) Test the Endpoint
```
python test_request.py
```

Quickstart: Backend for windows
```
cd backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py app.py
```