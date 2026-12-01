"""Web helpers kept compatible with AstrBot plugins."""

from __future__ import annotations

from quart import jsonify, request


def json_response(data: object, status_code: int = 200):
    """Return a JSON response using the current Quart application."""
    response = jsonify(data)
    response.status_code = status_code
    return response


def error_response(message: object, status_code: int = 400):
    """Return the response shape used by legacy AstrBot web handlers."""
    return json_response({"ok": False, "message": str(message)}, status_code)


__all__ = ["error_response", "json_response", "request"]
