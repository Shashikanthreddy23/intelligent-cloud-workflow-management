import os
import secrets
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from routes.workflow_routes import workflow_bp
from routes.monitor_routes import monitor_bp
from services.database import init_db

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
CORS(app, resources={
    r"/api/*": {"origins": "*", "allow_headers": ["Content-Type", "X-Workflow-Key"]},
    r"/health": {"origins": "*"}
})

# Initialize 6 SQLite WAL tables on startup
init_db()

@app.before_request
def require_workflow_api_key():
    expected_key = os.getenv("WORKFLOW_API_KEY")
    if not expected_key or not request.path.startswith("/api/") or request.method == "OPTIONS":
        return None

    supplied_key = request.headers.get("X-Workflow-Key", "")
    if not secrets.compare_digest(supplied_key, expected_key):
        return jsonify({"error": "Unauthorized"}), 401
    return None

app.register_blueprint(workflow_bp, url_prefix="/api")
app.register_blueprint(monitor_bp, url_prefix="/api")

@app.get("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.get("/index.html")
def index_page():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.get("/dashboard.html")
def dashboard_page():
    return send_from_directory(FRONTEND_DIR, "dashboard.html")

@app.get("/health")
def health():
    return {"status": "HEALTHY", "service": "flask_app"}

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, threaded=True)
