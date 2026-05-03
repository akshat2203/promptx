"""
PromptX v2 — AI Labs Routes
Free Playground, Prompt Comparison, and Live Agent Demo.
"""

from flask import Blueprint, request, jsonify

from services.llm_service import call_llama, check_ollama_health, clear_cache
from config.settings import SYSTEM_PROMPTS
from utils.decorators import handle_errors, require_json
from utils.helpers import get_field, get_int_field, parse_agent_trace

labs_bp = Blueprint("labs", __name__, url_prefix="/api")


# ── Playground ─────────────────────────────────────────────

@labs_bp.route("/playground", methods=["POST"])
@handle_errors
@require_json
def playground():
    data       = request.get_json()
    technique  = get_field(data, "technique",  default="direct")
    system     = get_field(data, "system",     default=SYSTEM_PROMPTS["playground_default"])
    prompt     = get_field(data, "prompt",     required=True)
    max_tokens = get_int_field(data, "max_tokens", default=400, min_val=50, max_val=2000)

    # Apply technique modifiers
    modifiers = {
        "cot":   "\n\nThink through this step by step:",
        "react": "\n\nThought:",
    }
    if technique in modifiers:
        prompt += modifiers[technique]

    result = call_llama(system_prompt=system, user_prompt=prompt, max_tokens=max_tokens)
    return jsonify({
        "result":    result["text"],
        "technique": technique,
        "meta":      _meta(result),
    })


# ── Compare ────────────────────────────────────────────────

@labs_bp.route("/compare", methods=["POST"])
@handle_errors
@require_json
def compare():
    data   = request.get_json()
    side   = get_field(data, "side",   required=True)
    prompt = get_field(data, "prompt", required=True)

    if side not in ("a", "b"):
        raise ValueError("'side' must be 'a' or 'b'.")

    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["compare"],
        user_prompt=prompt,
        max_tokens=500,
    )
    return jsonify({"result": result["text"], "side": side, "meta": _meta(result)})


# ── Agent Demo ─────────────────────────────────────────────

@labs_bp.route("/agent", methods=["POST"])
@handle_errors
@require_json
def agent_demo():
    data = request.get_json()
    task = get_field(data, "task", required=True)

    user_prompt = (
        f"Task: {task}\n\n"
        "Solve this step by step using the ReAct format:\n"
        "Thought: [your reasoning]\n"
        "Action: tool_name(\"[input]\")\n"
        "Observation: [result of action]\n"
        "...(repeat as many times as needed)\n"
        "Final Answer: [complete, well-explained answer]\n\n"
        "Available tools: search(query), calculate(expression), get_date(), summarize(text)\n\n"
        "Begin:"
    )
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["agent_demo"],
        user_prompt=user_prompt,
        max_tokens=800,
        use_cache=False,   # Agents should reason fresh each time
    )

    parsed = parse_agent_trace(result["text"])
    return jsonify({
        "trace": parsed["trace"],
        "final": parsed["final"],
        "raw":   result["text"],
        "meta":  _meta(result),
    })


# ── System Routes ──────────────────────────────────────────

@labs_bp.route("/health", methods=["GET"])
def health():
    """Check Ollama connectivity and model availability."""
    status = check_ollama_health()
    http_code = 200 if status["status"] == "ok" else 503
    return jsonify(status), http_code


@labs_bp.route("/cache/clear", methods=["POST"])
@handle_errors
def cache_clear():
    """Clear all cached LLM responses."""
    result = clear_cache()
    return jsonify({"message": f"Cleared {result['cleared']} cached entries."})


# ── Utility ────────────────────────────────────────────────

def _meta(result: dict) -> dict:
    return {
        "model":   result["model"],
        "latency": result["latency"],
        "tokens":  result["tokens"],
        "cached":  result["cached"],
    }
