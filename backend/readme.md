### THI Coding Assistant (CAT) Backend

A Flask backend implementing the Controller-Service pattern that connects to the Groq API for chat completions. Includes comprehensive testing and proper error handling.

---
## File Structure
```
app.py              # Flask application with Controller-Service pattern
groq_controller.py  # HTTP request handler & request validation
groq_service.py     # Business logic & Groq API integration
test_backend.py     # Comprehensive test suite
test_request.py     # Simple test client to send messages
requirements.txt    # Python dependencies
password.env        # Contains your GROQ_API_KEY
```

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

3) Install dependencies
```
pip install -r requirements.txt
```

4) Run the backend server
```
python app.py
```

### Testing

1) Run comprehensive test suite:
```
python test_backend.py
```

2) Test the API endpoint manually:
```
python test_request.py
```