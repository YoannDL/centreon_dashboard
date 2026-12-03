"""Read-only service monitoring dashboard for Centreon."""

from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template
from werkzeug.exceptions import HTTPException

from .config import Config
from .providers import ProviderError, make_provider

__version__ = "0.2.0"

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
log = logging.getLogger(__name__)


def create_app(config: Config | None = None, provider=None) -> Flask:
    cfg = config or Config.from_env()
    app = Flask(__name__)
    app.extensions["dashboard_config"] = cfg
    app.extensions["dashboard_provider"] = provider or make_provider(cfg)

    from .api import bp

    app.register_blueprint(bp)

    @app.get("/")
    def index():
        return render_template("index.html", refresh_seconds=cfg.refresh_seconds, provider=cfg.provider)

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.errorhandler(ProviderError)
    def provider_error(exc: ProviderError):
        return jsonify(error=str(exc)), 502

    @app.errorhandler(Exception)
    def unexpected(exc: Exception):
        if isinstance(exc, HTTPException):
            return jsonify(error=exc.description), exc.code
        log.exception("Unhandled error")
        return jsonify(error="internal error"), 500

    @app.after_request
    def security_headers(response):
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        if response.mimetype == "application/json":
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
