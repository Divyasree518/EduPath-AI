"""Production WSGI entry point for EduPath AI served with Waitress."""

import os

from waitress import serve
from werkzeug.middleware.proxy_fix import ProxyFix

from backend import create_app
from backend.config import load_env


def create_production_app():
    """Load environment configuration, initialize production Flask app, and apply ProxyFix if configured."""
    load_env()
    os.environ["FLASK_ENV"] = "production"
    os.environ["FLASK_DEBUG"] = "false"

    flask_app = create_app("production")
    flask_app.config["DEBUG"] = False

    proxy_count = int(flask_app.config.get("TRUSTED_PROXY_COUNT", 0) or 0)
    if proxy_count > 0:
        flask_app.wsgi_app = ProxyFix(
            flask_app.wsgi_app,
            x_for=proxy_count,
            x_proto=proxy_count,
            x_host=proxy_count,
        )
    return flask_app


if __name__ == "__main__":
    app = create_production_app()
    host = app.config.get("WAITRESS_HOST", "127.0.0.1")
    port = int(app.config.get("WAITRESS_PORT", 8000))
    threads = max(2, int(app.config.get("WAITRESS_THREADS", 8)))
    max_body = int(app.config.get("MAX_CONTENT_LENGTH", 6 * 1024 * 1024))

    serve(
        app,
        host=host,
        port=port,
        threads=threads,
        max_request_body_size=max_body,
        ident="EduPath-AI",
    )
