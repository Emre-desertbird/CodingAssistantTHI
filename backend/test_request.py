import requests

# ------------------------------------------------------------
# Simple test script for the local Flask backend (/groq endpoint)
# Sends a POST request with a JSON message and prints the response.
# ------------------------------------------------------------

def main():
    url = "http://localhost:3000/groq"
    payload = {"message": "Hello, Qwen. How are you today?"}

    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()  # raise exception on HTTP errors
        print("Response:", response.text)
    except requests.RequestException as e:
        print("Request failed:", e)


if __name__ == "__main__":
    main()