# app/main.py
from flask import Flask, request, jsonify
from threading import Lock
from typing import Dict

ALLOWED_PHONE_CHARS = set("0123456789 +()-")

_store: Dict[int, dict] = {}
_next_id = 1
_lock = Lock()

def _validate_payload(payload: dict) -> tuple[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("payload must be JSON object")
    name = (payload.get("name") or "").strip()
    phone = (payload.get("phone") or "").strip()
    if not name:
        raise ValueError("name is required")
    if not phone or not all(ch in ALLOWED_PHONE_CHARS for ch in phone) or not any(ch.isdigit() for ch in phone):
        raise ValueError("invalid phone (digits and + ( ) - space allowed)")
    return name, phone


def create_app():
    app = Flask(__name__)

    @app.get("/contacts")
    def list_contacts():
        data = sorted(_store.values(), key=lambda x: x["id"], reverse=True)
        return jsonify(data)

    @app.post("/contacts")
    def create_contact():
        try:
            name, phone = _validate_payload(request.get_json(force=True, silent=False))
        except ValueError as ve:
            return jsonify(error=str(ve)), 400

        global _next_id
        with _lock:
            cid = _next_id
            _next_id += 1
            contact = {"id": cid, "name": name, "phone": phone}
            _store[cid] = contact
        return jsonify(contact), 201

    @app.get("/contacts/<int:contact_id>")
    def get_contact(contact_id: int):
        c = _store.get(contact_id)
        if not c:
            return jsonify(error="not found"), 404
        return jsonify(c)

    @app.put("/contacts/<int:contact_id>")
    def update_contact(contact_id: int):
        try:
            name, phone = _validate_payload(request.get_json(force=True, silent=False))
        except ValueError as ve:
            return jsonify(error=str(ve)), 400

        with _lock:
            if contact_id not in _store:
                return jsonify(error="not found"), 404
            _store[contact_id] = {"id": contact_id, "name": name, "phone": phone}
            return jsonify(_store[contact_id])

    @app.delete("/contacts/<int:contact_id>")
    def delete_contact(contact_id: int):
        with _lock:
            if _store.pop(contact_id, None) is None:
                return jsonify(error="not found"), 404
        return ("", 204)

    @app.get("/health")
    def health():
        return jsonify(ok=True)

    return app


def _init_default_data():
    global _next_id
    defaults = [
        {"name": "Alice", "phone": "+1 (555) 123-4567"},
        {"name": "Bob", "phone": "+1 (555) 987-6543"},
        {"name": "Charlie", "phone": "614-222-7788"},
    ]
    for d in defaults:
        _store[_next_id] = {"id": _next_id, **d}
        _next_id += 1


if __name__ == "__main__":
    _init_default_data()
    app = create_app()
    print("✅ Initialized with demo contacts:")
    for c in _store.values():
        print(c)
    app.run(host="0.0.0.0", port=8000, debug=True)