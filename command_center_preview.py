from pathlib import Path
from flask import Flask, send_file, jsonify

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent

@app.get("/")
def index():
    return send_file(ROOT / "command_center" / "index.html")

@app.get("/health")
def health():
    return jsonify({"status": "healthy", "mode": "command_center_preview"})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
