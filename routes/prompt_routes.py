"""
PromptX v2 — Prompt Engineering Routes
Handles all 10 prompt engineering technique endpoints.
"""

from flask import Blueprint, request, jsonify

from services.llm_service import call_llama
from config.settings import SYSTEM_PROMPTS, OUTPUT_FORMAT_INSTRUCTIONS, PARSER_INSTRUCTIONS
from utils.decorators import handle_errors, require_json
from utils.helpers import (
    safe_input, get_field, get_int_field,
    parse_few_shot_examples, fill_template, build_rag_prompt,
)

prompt_bp = Blueprint("prompt", __name__, url_prefix="/api")


# ── 1. Zero-Shot ───────────────────────────────────────────

@prompt_bp.route("/zero-shot", methods=["POST"])
@handle_errors
@require_json
def zero_shot():
    data  = request.get_json()
    task  = get_field(data, "task",  required=True)
    text  = get_field(data, "input", required=True)

    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["zero_shot"],
        user_prompt=f"{task}\n\n\"{text}\"",
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── 2. Few-Shot ────────────────────────────────────────────

@prompt_bp.route("/few-shot", methods=["POST"])
@handle_errors
@require_json
def few_shot():
    data       = request.get_json()
    examples   = get_field(data, "examples", required=True)
    test_input = get_field(data, "input",    required=True)

    formatted = parse_few_shot_examples(examples)
    if not formatted:
        raise ValueError("No valid examples found. Use format: input | output")

    user_prompt = f"{formatted}\nInput: \"{test_input}\" →"

    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["few_shot"],
        user_prompt=user_prompt,
        max_tokens=100,
    )
    return jsonify({"result": result["text"].strip(), "meta": _meta(result)})


# ── 3. Chain-of-Thought ────────────────────────────────────

@prompt_bp.route("/cot", methods=["POST"])
@handle_errors
@require_json
def chain_of_thought():
    data       = request.get_json()
    problem    = get_field(data, "input",       required=True)
    show_steps = data.get("show_steps", True)   # hide reasoning option

    system = SYSTEM_PROMPTS["cot_full"] if show_steps else SYSTEM_PROMPTS["cot_answer_only"]
    suffix = "\n\nLet's think step by step:" if show_steps else ""

    result = call_llama(
        system_prompt=system,
        user_prompt=problem + suffix,
        max_tokens=800,
    )
    return jsonify({"result": result["text"], "show_steps": show_steps, "meta": _meta(result)})


@prompt_bp.route("/cot-without", methods=["POST"])
@handle_errors
@require_json
def cot_without():
    data    = request.get_json()
    problem = get_field(data, "input", required=True)

    result = call_llama(
        system_prompt="Answer the question directly and concisely. No reasoning shown.",
        user_prompt=problem,
        max_tokens=300,
    )
    return jsonify({"result": "[WITHOUT CoT]\n" + result["text"], "meta": _meta(result)})


# ── 4. Role Prompting ──────────────────────────────────────

@prompt_bp.route("/role", methods=["POST"])
@handle_errors
@require_json
def role_prompting():
    data        = request.get_json()
    role        = get_field(data, "role",  default="expert")
    text        = get_field(data, "input", required=True)
    custom_role = get_field(data, "custom_role", default="")

    role_map = {
        "expert":  SYSTEM_PROMPTS["role_expert"],
        "teacher": SYSTEM_PROMPTS["role_teacher"],
        "ceo":     SYSTEM_PROMPTS["role_ceo"],
        "poet":    SYSTEM_PROMPTS["role_poet"],
        "custom":  custom_role or "You are a helpful assistant.",
    }
    system = role_map.get(role, role_map["expert"])

    result = call_llama(system_prompt=system, user_prompt=text)
    return jsonify({"result": result["text"], "role": role, "meta": _meta(result)})


# ── 5. Self-Consistency ────────────────────────────────────

@prompt_bp.route("/self-consistency", methods=["POST"])
@handle_errors
@require_json
def self_consistency():
    data    = request.get_json()
    problem = get_field(data, "input", required=True)

    user_prompt = (
        f"Problem: {problem}\n\n"
        "Generate 3 completely independent reasoning paths to solve this.\n"
        "Label them Path 1, Path 2, Path 3.\n"
        "After all 3 paths, state:\nConsensus Answer: <the most consistent answer>"
    )
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["self_consistency"],
        user_prompt=user_prompt,
        max_tokens=1000,
        use_cache=False,   # SC should not be cached — diversity matters
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── 6. Tree of Thought ─────────────────────────────────────

@prompt_bp.route("/tree-of-thought", methods=["POST"])
@handle_errors
@require_json
def tree_of_thought():
    data    = request.get_json()
    problem = get_field(data, "input", required=True)

    user_prompt = (
        f"Problem: {problem}\n\n"
        "Three experts will independently approach this problem:\n\n"
        "Expert 1 (Analytical/Data-driven approach):\n"
        "Expert 2 (Creative/Unconventional approach):\n"
        "Expert 3 (Practical/Systems-thinking approach):\n\n"
        "After all 3 perspectives, synthesize the best solution:"
    )
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["tree_of_thought"],
        user_prompt=user_prompt,
        max_tokens=1000,
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── 7. ReAct ───────────────────────────────────────────────

@prompt_bp.route("/react", methods=["POST"])
@handle_errors
@require_json
def react_prompting():
    data = request.get_json()
    task = get_field(data, "input", required=True)

    user_prompt = (
        f"Task: {task}\n\n"
        "Solve this using the ReAct format:\n"
        "Thought: [reasoning]\n"
        "Action: [what you are doing / calculating]\n"
        "Observation: [result]\n"
        "... (repeat as needed)\n"
        "Final Answer: [answer]\n\nBegin:"
    )
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["react_agent"],
        user_prompt=user_prompt,
        max_tokens=700,
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── 8. RAG Prompting ───────────────────────────────────────

@prompt_bp.route("/rag", methods=["POST"])
@handle_errors
@require_json
def rag_prompt():
    data     = request.get_json()
    context  = get_field(data, "context",  required=True)
    question = get_field(data, "question", required=True)

    user_prompt = build_rag_prompt(context, question)

    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["rag"],
        user_prompt=user_prompt,
        max_tokens=600,
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── 9. Output Formatting ───────────────────────────────────

@prompt_bp.route("/output-format", methods=["POST"])
@handle_errors
@require_json
def output_format():
    data        = request.get_json()
    format_type = get_field(data, "format_type", default="json")
    text        = get_field(data, "input",       required=True)

    instruction = OUTPUT_FORMAT_INSTRUCTIONS.get(
        format_type,
        OUTPUT_FORMAT_INSTRUCTIONS["json"]
    )
    system = f"{SYSTEM_PROMPTS['output_formatter']} {instruction}"

    result = call_llama(system_prompt=system, user_prompt=text, max_tokens=600)
    return jsonify({
        "result":      result["text"],
        "format_type": format_type,
        "meta":        _meta(result),
    })


# ── 10. Meta-Prompting ─────────────────────────────────────

@prompt_bp.route("/meta-prompt", methods=["POST"])
@handle_errors
@require_json
def meta_prompt():
    data = request.get_json()
    task = get_field(data, "input", required=True)

    user_prompt = (
        f"Task to accomplish: \"{task}\"\n\n"
        "Write a highly optimized prompt for this task. "
        "Include: role assignment, clear instructions, "
        "output format specification, edge case handling, "
        "and an example if helpful. "
        "The prompt must be immediately usable — no placeholders left unfilled."
    )
    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["meta_prompt"],
        user_prompt=user_prompt,
        max_tokens=700,
    )
    return jsonify({"result": result["text"], "meta": _meta(result)})


# ── Utility ────────────────────────────────────────────────

def _meta(result: dict) -> dict:
    """Extract metadata from LLM result for client display."""
    return {
        "model":   result["model"],
        "latency": result["latency"],
        "tokens":  result["tokens"],
        "cached":  result["cached"],
    }
