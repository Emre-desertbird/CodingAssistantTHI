import requests

data = {"message": "Hello"}
response = requests.post("http://localhost:3000/groq", json=data)
print(response.text)