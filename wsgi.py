"""WSGI entrypoint for local development and production Gunicorn deployment."""
from __future__ import annotations

import os

from app import create_app

app = create_app(os.getenv("FLASK_CONFIG", "demo_sandbox"))

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=app.config.get("DEBUG", False))
