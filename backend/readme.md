### thi-coding-assistant (Backend)

A minimal Python Flask backend for the Mini Chat extension.  
It provides a simple API endpoint returning “Hello World” to verify backend setup and connectivity with the VS Code extension.

---

### Quick Start (copy-paste order)

## Create + activate virtual environment

cd backend
python -m venv venv

# Windows
venv\Scripts\activate       
# macOS / Linux
source venv/bin/activate    

## Install all required dependencies
pip install -r requirements.txt

## Install Flask
pip install flask
pip freeze > requirements.txt

## Run the backend server
python app.py

## Test endpoints

# Confirm proper server-client communication

# HTML Respone
http://localhost:3000/HTML

# JSON response
http://localhost:3000/JSON