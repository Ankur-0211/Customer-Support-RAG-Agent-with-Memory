"""
Flask entrypoint. Owns HTTP routing and session wiring only -- all RAG/memory
logic lives in src/, unchanged from the Streamlit version.
"""
import os
import uuid

from flask import Flask, request, jsonify, session, render_template

from src.rag.chain import RagChain
from src.memory.session_memory import SessionMemory

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-in-production")

# Loaded once at process startup -- mirrors st.cache_resource behavior.
_chain = None
_chain_error = None
try:
    _chain = RagChain()
except Exception as e:
    _chain_error = str(e)

# Server-side session memory store: session_id -> SessionMemory.
# Works because Render runs this as a single persistent process, unlike
# serverless platforms where in-memory state doesn't survive between requests.
_SESSIONS = {}


def _get_memory() -> SessionMemory:
    if "session_id" not in session:
        session["session_id"] = str(uuid.uuid4())
    sid = session["session_id"]
    if sid not in _SESSIONS:
        _SESSIONS[sid] = SessionMemory()
    return _SESSIONS[sid]


def _citation_to_dict(c):
    return {
        "chunk_id": c.chunk_id,
        "source": c.source,
        "section": c.section,
        "start_line": c.start_line,
        "end_line": c.end_line,
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    if _chain is None:
        return jsonify({"error": f"Server not configured correctly: {_chain_error}"}), 500

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()

    if not message:
        return jsonify({"error": "Message cannot be empty"}), 400
    if len(message) > 2000:
        return jsonify({"error": "Message too long (max 2000 characters)"}), 400

    memory = _get_memory()
    response = _chain.ask(message, memory)

    return jsonify({
        "answer": response.answer,
        "citations": [_citation_to_dict(c) for c in response.citations],
    }), 200


@app.route("/api/clear", methods=["POST"])
def clear():
    sid = session.get("session_id")
    if sid and sid in _SESSIONS:
        _SESSIONS[sid].clear()
    return jsonify({"status": "ok"}), 200


@app.route("/api/health")
def health():
    status = "ok" if _chain is not None else "error"
    return jsonify({"status": status, "error": _chain_error}), (200 if _chain else 500)


if __name__ == "__main__":
    app.run(debug=True, port=5000)