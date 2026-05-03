"""
PromptX v2 — LLM Service
Ollama / Llama 3 integration with caching, latency tracking, and structured logging.
"""

import time
import hashlib
import json
import logging
from functools import lru_cache
from collections import OrderedDict
from typing import Optional

import requests

from config.settings import (
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
    DEFAULT_MAX_TOKENS,
    MAX_TOKENS_LIMIT,
    CACHE_ENABLED,
    CACHE_TTL,
    CACHE_MAX_SIZE,
    REDIS_URL,
)

logger = logging.getLogger("promptx.llm")

# ─────────────────────────────────────────────────────────────
#  Simple TTL In-Memory Cache
# ─────────────────────────────────────────────────────────────

class TTLCache:
    """Thread-safe in-memory LRU + TTL cache."""

    def __init__(self, maxsize: int = 128, ttl: int = 300):
        self._store: OrderedDict = OrderedDict()
        self._maxsize = maxsize
        self._ttl = ttl

    def _make_key(self, system: str, user: str, max_tokens: int) -> str:
        raw = f"{system}||{user}||{max_tokens}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, system: str, user: str, max_tokens: int) -> Optional[str]:
        key = self._make_key(system, user, max_tokens)
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.time() > expires_at:
            del self._store[key]
            return None
        # Move to end (LRU)
        self._store.move_to_end(key)
        return value

    def set(self, system: str, user: str, max_tokens: int, value: str) -> None:
        key = self._make_key(system, user, max_tokens)
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = (value, time.time() + self._ttl)
        if len(self._store) > self._maxsize:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)


# ── Optional Redis cache ────────────────────────────────────
def _make_redis_cache():
    if not REDIS_URL:
        return None
    try:
        import redis
        r = redis.from_url(REDIS_URL, decode_responses=True)
        r.ping()
        logger.info("Redis cache connected at %s", REDIS_URL)
        return r
    except Exception as exc:
        logger.warning("Redis unavailable (%s), falling back to in-memory cache.", exc)
        return None


_memory_cache = TTLCache(maxsize=CACHE_MAX_SIZE, ttl=CACHE_TTL)
_redis_client  = _make_redis_cache()


def _cache_get(system: str, user: str, max_tokens: int) -> Optional[str]:
    if not CACHE_ENABLED:
        return None
    if _redis_client:
        key = _memory_cache._make_key(system, user, max_tokens)
        return _redis_client.get(f"promptx:{key}")
    return _memory_cache.get(system, user, max_tokens)


def _cache_set(system: str, user: str, max_tokens: int, value: str) -> None:
    if not CACHE_ENABLED:
        return
    if _redis_client:
        key = _memory_cache._make_key(system, user, max_tokens)
        _redis_client.setex(f"promptx:{key}", CACHE_TTL, value)
    else:
        _memory_cache.set(system, user, max_tokens, value)


# ─────────────────────────────────────────────────────────────
#  Core LLM Call
# ─────────────────────────────────────────────────────────────

def call_llama(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    use_cache: bool = True,
) -> dict:
    """
    Call Llama 3 via Ollama.

    Returns:
        {
            "text":     str,      # model response
            "latency":  float,    # seconds
            "cached":   bool,
            "model":    str,
            "tokens":   int,      # approx token count
        }
    """
    # Cap tokens
    max_tokens = min(max_tokens, MAX_TOKENS_LIMIT)

    # Cache check
    if use_cache:
        cached = _cache_get(system_prompt, user_prompt, max_tokens)
        if cached:
            logger.info(
                "cache_hit model=%s tokens_approx=%d",
                OLLAMA_MODEL, round(len(cached) / 4)
            )
            return {
                "text":    cached,
                "latency": 0.0,
                "cached":  True,
                "model":   OLLAMA_MODEL,
                "tokens":  round(len(cached) / 4),
            }

    # Build request payload
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system",    "content": system_prompt},
            {"role": "user",      "content": user_prompt},
        ],
        "stream": False,
        "options": {
            "num_predict": max_tokens,
            "temperature": 0.7,
        },
    }

    start = time.perf_counter()
    logger.info(
        "llm_request model=%s prompt_chars=%d max_tokens=%d",
        OLLAMA_MODEL, len(user_prompt), max_tokens
    )

    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=OLLAMA_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Cannot connect to Ollama. "
            "Make sure Ollama is running: `ollama serve`"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(
            f"Ollama request timed out after {OLLAMA_TIMEOUT}s. "
            "Try a shorter prompt or increase OLLAMA_TIMEOUT."
        )
    except requests.exceptions.HTTPError as exc:
        raise RuntimeError(f"Ollama HTTP error: {exc}")

    latency = round(time.perf_counter() - start, 3)

    # Extract text from Ollama response
    text = (
        data.get("message", {}).get("content", "")
        or data.get("response", "")
        or ""
    ).strip()

    if not text:
        raise RuntimeError("Ollama returned an empty response.")

    approx_tokens = round(len(text) / 4)

    logger.info(
        "llm_response model=%s latency=%.3fs tokens_approx=%d cached=False",
        OLLAMA_MODEL, latency, approx_tokens
    )

    # Store in cache
    if use_cache:
        _cache_set(system_prompt, user_prompt, max_tokens, text)

    return {
        "text":    text,
        "latency": latency,
        "cached":  False,
        "model":   OLLAMA_MODEL,
        "tokens":  approx_tokens,
    }


# ─────────────────────────────────────────────────────────────
#  Health Check
# ─────────────────────────────────────────────────────────────

def check_ollama_health() -> dict:
    """Return Ollama server status and available models."""
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        return {
            "status":         "ok",
            "ollama_url":     OLLAMA_BASE_URL,
            "active_model":   OLLAMA_MODEL,
            "available_models": models,
            "model_loaded":   OLLAMA_MODEL in models,
            "cache_enabled":  CACHE_ENABLED,
            "cache_size":     _memory_cache.size,
            "redis_connected": _redis_client is not None,
        }
    except Exception as exc:
        return {
            "status":       "error",
            "ollama_url":   OLLAMA_BASE_URL,
            "active_model": OLLAMA_MODEL,
            "error":        str(exc),
        }


def clear_cache() -> dict:
    """Clear all cached responses."""
    if _redis_client:
        keys = _redis_client.keys("promptx:*")
        if keys:
            _redis_client.delete(*keys)
        cleared = len(keys)
    else:
        cleared = _memory_cache.size
        _memory_cache.clear()
    logger.info("cache_cleared entries=%d", cleared)
    return {"cleared": cleared}
