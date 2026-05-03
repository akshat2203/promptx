"""
PromptX v2 — Decorators
Reusable decorators for route-level error handling, logging, and timing.
"""

import time
import logging
import functools
from flask import request, jsonify

logger = logging.getLogger("promptx.routes")


def handle_errors(f):
    """
    Decorator that wraps any route function with:
    - Structured error logging
    - Consistent JSON error responses
    - Latency tracking per request
    Eliminates repetitive try/except blocks across all routes.
    """
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        route = request.path
        method = request.method

        logger.info("request_start route=%s method=%s", route, method)

        try:
            result = f(*args, **kwargs)
            latency = round(time.perf_counter() - start, 3)
            logger.info(
                "request_ok route=%s method=%s latency=%.3fs",
                route, method, latency
            )
            return result

        except ValueError as exc:
            latency = round(time.perf_counter() - start, 3)
            logger.warning(
                "validation_error route=%s error=%s latency=%.3fs",
                route, str(exc), latency
            )
            return jsonify({"error": str(exc), "type": "validation_error"}), 400

        except RuntimeError as exc:
            latency = round(time.perf_counter() - start, 3)
            logger.error(
                "runtime_error route=%s error=%s latency=%.3fs",
                route, str(exc), latency
            )
            return jsonify({"error": str(exc), "type": "runtime_error"}), 502

        except Exception as exc:
            latency = round(time.perf_counter() - start, 3)
            logger.exception(
                "unhandled_error route=%s error=%s latency=%.3fs",
                route, str(exc), latency
            )
            return jsonify({
                "error": "An unexpected error occurred. Check server logs.",
                "type": "internal_error"
            }), 500

    return wrapper


def require_json(f):
    """
    Decorator that ensures the request Content-Type is application/json
    and that the body is valid JSON.
    """
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        if not request.is_json:
            return jsonify({
                "error": "Content-Type must be application/json",
                "type": "bad_request"
            }), 415
        if request.get_json(silent=True) is None:
            return jsonify({
                "error": "Request body must be valid JSON",
                "type": "bad_request"
            }), 400
        return f(*args, **kwargs)
    return wrapper


def log_llm_call(label: str):
    """
    Decorator factory that logs the label of the LLM call being made.
    Usage: @log_llm_call("zero_shot")
    """
    def decorator(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            logger.info("llm_call label=%s", label)
            return f(*args, **kwargs)
        return wrapper
    return decorator
