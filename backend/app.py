from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

@app.route("/JSON")
def json_demo():
    # Minimal JSON demo endpoint
    return jsonify({"message": "Hello World"})

@app.route("/HTML")
def html_demo():
    # Minimal HTML demo endpoint
    html_template = """
    <html>
      <head>
        <title>Hello World App</title>
      </head>
      <body>
        <h2>Hello World</h2>
      </body>
    </html>
    """
    return render_template_string(html_template)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000, debug=True)