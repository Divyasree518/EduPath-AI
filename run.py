"""Application entry point for EduPath AI Flask backend."""

import os
from backend import create_app
from backend.config import load_env

load_env()

app = create_app()

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", app.config.get("HOST", "127.0.0.1"))
    port = int(os.getenv("FLASK_PORT", app.config.get("PORT", 5000)))
    debug = app.config.get("DEBUG", False)
    app.run(host=host, port=port, debug=debug)
