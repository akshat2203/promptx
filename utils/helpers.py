"""
PromptX v2 — Helpers
Input sanitization, validation, prompt injection guards, and common utilities.
"""

import re
import logging
from typing import Any

from config.settings import (
    MAX_INPUT_LENGTH,
    MAX_PROMPT_LENGTH,
    INJECTION_KEYWORDS,
)

logger = logging.getLogger("promptx.helpers")


# ─────────────────────────────────────────────────────────────
#  Input Sanitization
# ─────────────────────────────────────────────────────────────

def sanitize_input(text: Any, max_length: int = MAX_INPUT_LENGTH) -> str:
    """
    Sanitize user input:
    - Convert to string
    - Strip leading/trailing whitespace
    - Remove null bytes
    - Truncate to max_length
    """
    if text is None:
        return ""
    text = str(text).strip()
    text = text.replace("\x00", "")        # Remove null bytes
    text = re.sub(r"[\r\n]{3,}", "\n\n", text)   # Collapse excessive newlines
    if len(text) > max_length:
        logger.warning(
            "input_truncated original_len=%d max_len=%d",
            len(text), max_length
        )
        text = text[:max_length]
    return text


def sanitize_prompt(text: Any) -> str:
    """Sanitize with the larger prompt length limit (for system messages)."""
    return sanitize_input(text, max_length=MAX_PROMPT_LENGTH)


# ─────────────────────────────────────────────────────────────
#  Prompt Injection Guard
# ─────────────────────────────────────────────────────────────

def check_prompt_injection(text: str) -> None:
    """
    Raise ValueError if text contains known injection patterns.
    This is a basic heuristic guard — not a complete solution.
    """
    lower = text.lower()
    for keyword in INJECTION_KEYWORDS:
        if keyword in lower:
            logger.warning(
                "prompt_injection_detected keyword=%r input_preview=%r",
                keyword, text[:80]
            )
            raise ValueError(
                "Input contains potentially unsafe content. "
                "Please rephrase your request."
            )


def safe_input(text: Any, check_injection: bool = True) -> str:
    """
    Full pipeline: sanitize + optional injection check.
    Use this for all user-supplied text before passing to LLM.
    """
    cleaned = sanitize_input(text)
    if check_injection and cleaned:
        check_prompt_injection(cleaned)
    return cleaned


# ─────────────────────────────────────────────────────────────
#  Request Parsing
# ─────────────────────────────────────────────────────────────

def get_field(data: dict, key: str, default: str = "", required: bool = False) -> str:
    """
    Extract and sanitize a string field from a request dict.
    Raises ValueError if required and missing/empty.
    """
    value = data.get(key, default)
    cleaned = sanitize_input(value)
    if required and not cleaned:
        raise ValueError(f"Field '{key}' is required and cannot be empty.")
    return cleaned


def get_int_field(data: dict, key: str, default: int, min_val: int = 1, max_val: int = 2000) -> int:
    """Extract and validate an integer field from a request dict."""
    try:
        value = int(data.get(key, default))
    except (TypeError, ValueError):
        raise ValueError(f"Field '{key}' must be an integer.")
    if not (min_val <= value <= max_val):
        raise ValueError(f"Field '{key}' must be between {min_val} and {max_val}.")
    return value


# ─────────────────────────────────────────────────────────────
#  Few-Shot Parser
# ─────────────────────────────────────────────────────────────

def parse_few_shot_examples(raw: str) -> str:
    """
    Parse 'input | output' format into formatted few-shot prompt lines.
    Returns the formatted string ready to append the test input to.
    """
    lines = []
    for line in raw.splitlines():
        line = line.strip()
        if "|" not in line:
            continue
        parts = line.split("|", 1)
        inp  = parts[0].strip()
        out  = parts[1].strip()
        if inp and out:
            lines.append(f'Input: "{inp}" → {out}')
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
#  Template Filler
# ─────────────────────────────────────────────────────────────

def fill_template(template: str, variables: dict) -> str:
    """
    Replace {variable} placeholders in template with values from dict.
    Unknown placeholders are left as-is.
    """
    result = template
    for key, value in variables.items():
        result = result.replace("{" + key + "}", sanitize_input(value))
    return result


# ─────────────────────────────────────────────────────────────
#  RAG Context Builder
# ─────────────────────────────────────────────────────────────

def build_rag_prompt(context: str, question: str) -> str:
    """
    Structure a RAG prompt with clear context/question separation.
    Improves retrieval accuracy by making boundaries explicit.
    """
    return (
        "=== CONTEXT START ===\n"
        f"{context.strip()}\n"
        "=== CONTEXT END ===\n\n"
        f"Question: {question.strip()}\n\n"
        "Answer (cite the relevant context passage in your response):"
    )


# ─────────────────────────────────────────────────────────────
#  Agent Trace Parser
# ─────────────────────────────────────────────────────────────

def parse_agent_trace(raw_text: str) -> dict:
    """
    Parse ReAct agent output into structured trace + final answer.
    Returns:
        {
            "trace": [{"cls": "thought|action|observation", "msg": str}],
            "final": str
        }
    """
    trace = []
    final = ""

    for line in raw_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith("thought:"):
            trace.append({"cls": "thought", "msg": line})
        elif line.lower().startswith("action:"):
            trace.append({"cls": "action", "msg": line})
        elif line.lower().startswith("observation:"):
            trace.append({"cls": "observation", "msg": line})
        elif line.lower().startswith("final answer:"):
            final = line[len("final answer:"):].strip()

    # If no "Final Answer:" line found, use entire response as final
    if not final:
        final = raw_text.strip()

    return {"trace": trace, "final": final}
