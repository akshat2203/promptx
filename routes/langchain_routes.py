"""
PromptX v2 — LangChain Routes
Simulates and teaches all 7 LangChain topics via live LLM demos.
"""

from flask import Blueprint, request, jsonify

from services.llm_service import call_llama
from config.settings import SYSTEM_PROMPTS, PARSER_INSTRUCTIONS
from utils.decorators import handle_errors, require_json
from utils.helpers import (
    safe_input, get_field, get_int_field,
    fill_template, build_rag_prompt,
)

langchain_bp = Blueprint("langchain", __name__, url_prefix="/api")


# ── LangChain 1: LLMs & Chains ────────────────────────────

@langchain_bp.route("/lc-chain", methods=["POST"])
@handle_errors
@require_json
def lc_chain():
    data       = request.get_json()
    chain_type = get_field(data, "chain_type", default="basic")
    text       = get_field(data, "input",      required=True)

    system_map = {
        "basic":      SYSTEM_PROMPTS["lc_basic"],
        "sequential": SYSTEM_PROMPTS["lc_sequential"],
        "router":     SYSTEM_PROMPTS["lc_router"],
    }
    system = system_map.get(chain_type, system_map["basic"])

    result = call_llama(system_prompt=system, user_prompt=text, max_tokens=600)
    return jsonify({
        "result":     f"[LangChain {chain_type} chain output]\n\n{result['text']}",
        "chain_type": chain_type,
        "meta":       _meta(result),
    })


# ── LangChain 2: PromptTemplates ──────────────────────────

@langchain_bp.route("/lc-template", methods=["POST"])
@handle_errors
@require_json
def lc_template():
    data     = request.get_json()
    template = get_field(data, "template", required=True)
    variables = {
        "domain":   get_field(data, "var1"),
        "topic":    get_field(data, "var2"),
        "audience": get_field(data, "var3"),
    }

    filled = fill_template(template, variables)
    if not filled.strip():
        raise ValueError("Template resulted in an empty prompt after filling variables.")

    result = call_llama(
        system_prompt="You are a helpful assistant. Follow the instructions in the prompt precisely.",
        user_prompt=filled,
        max_tokens=600,
    )
    return jsonify({
        "filled": filled,
        "result": result["text"],
        "meta":   _meta(result),
    })


# ── LangChain 3: Memory ────────────────────────────────────

@langchain_bp.route("/memory-chat", methods=["POST"])
@handle_errors
@require_json
def memory_chat():
    """
    Stateless server — history is sent by the client each turn.
    Client maintains memoryChatHistory array and sends it on every request.
    """
    data    = request.get_json()
    message = get_field(data, "message", required=True)
    history = data.get("history", [])

    if not isinstance(history, list):
        raise ValueError("'history' must be a list of message objects.")

    # Validate and sanitize history entries
    clean_history = []
    for entry in history[-20:]:   # cap at last 20 turns
        if isinstance(entry, dict) and entry.get("role") in ("user", "assistant"):
            clean_history.append({
                "role":    entry["role"],
                "content": safe_input(entry.get("content", ""))[:2000],
            })

    # Append the new message
    clean_history.append({"role": "user", "content": message})

    # Build the conversation prompt from history
    convo = "\n".join(
        f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
        for m in clean_history
    )

    result = call_llama(
        system_prompt=(
            "You are a friendly, memory-aware assistant. "
            "The conversation history is provided below. "
            "Remember everything said and reference it naturally when relevant."
        ),
        user_prompt=convo + "\nAssistant:",
        max_tokens=400,
        use_cache=False,   # never cache conversation turns
    )

    reply = result["text"].strip()

    # Return updated history to client
    updated_history = clean_history + [{"role": "assistant", "content": reply}]
    return jsonify({"reply": reply, "history": updated_history, "meta": _meta(result)})


# ── LangChain 4: Tools & Agents ───────────────────────────

@langchain_bp.route("/lc-agent", methods=["POST"])
@handle_errors
@require_json
def lc_agent():
    data = request.get_json()
    task = get_field(data, "input", required=True)

    user_prompt = (
        f"Task: {task}\n\n"
        "Simulate a LangChain ReAct agent solving this. "
        "Use the trace format:\n"
        "Thought: [reasoning]\n"
        "Action: tool_name(\"[input]\")\n"
        "Observation: [result]\n"
        "...\n"
        "Final Answer: [answer]"
    )
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["lc_agent"],
        user_prompt=user_prompt,
        max_tokens=700,
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── LangChain 5: RAG Pipeline ─────────────────────────────

@langchain_bp.route("/lc-rag", methods=["POST"])
@handle_errors
@require_json
def lc_rag():
    data  = request.get_json()
    docs  = get_field(data, "docs",  required=True)
    query = get_field(data, "query", required=True)

    user_prompt = build_rag_prompt(docs, query)

    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["lc_rag"],
        user_prompt=user_prompt,
        max_tokens=600,
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── LangChain 6: Output Parsers ───────────────────────────

@langchain_bp.route("/lc-parser", methods=["POST"])
@handle_errors
@require_json
def lc_parser():
    data        = request.get_json()
    parser_type = get_field(data, "parser_type", default="json")
    text        = get_field(data, "input",       required=True)

    instruction = PARSER_INSTRUCTIONS.get(
        parser_type,
        PARSER_INSTRUCTIONS["json"]
    )
    system = f"{SYSTEM_PROMPTS['lc_parser']} {instruction}"

    result = call_llama(system_prompt=system, user_prompt=text, max_tokens=600)
    return jsonify({
        "result":      result["text"],
        "parser_type": parser_type,
        "meta":        _meta(result),
    })


# ── LangChain 7: Callbacks & Observability ────────────────

@langchain_bp.route("/lc-callback", methods=["POST"])
@handle_errors
@require_json
def lc_callback():
    """
    Simulates LangChain callback events by tracking real latency
    and character counts — mimicking on_llm_start/end events.
    """
    import time
    data = request.get_json()
    text = get_field(data, "input", required=True)

    t0     = time.perf_counter()
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["lc_callback"],
        user_prompt=text,
        max_tokens=400,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000)

    log_entries = [
        {"cls": "thought",     "msg": '[on_chain_start] Chain "PromptXChain" started...'},
        {"cls": "action",      "msg": f"[on_llm_start] LLM called | model={result['model']} | prompt_chars={len(text)}"},
        {"cls": "observation", "msg": f"[on_llm_end] Response received | chars={len(result['text'])} | latency={latency_ms}ms | ~tokens={result['tokens']} | cached={result['cached']}"},
        {"cls": "final",       "msg": "[on_chain_end] Chain finished successfully ✅"},
    ]

    return jsonify({
        "result": result["text"],
        "log":    log_entries,
        "meta":   _meta(result),
    })


# ── Utility ────────────────────────────────────────────────

def _meta(result: dict) -> dict:
    return {
        "model":   result["model"],
        "latency": result["latency"],
        "tokens":  result["tokens"],
        "cached":  result["cached"],
    }
