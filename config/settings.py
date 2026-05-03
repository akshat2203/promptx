"""
PromptX v2 — Configuration & Settings
All environment variables and app-wide constants live here.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── Core ───────────────────────────────────────────────────
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise EnvironmentError(
        "SECRET_KEY environment variable is required. "
        "Set it in your .env file."
    )

DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
PORT  = int(os.environ.get("PORT", 5000))
HOST  = os.environ.get("HOST", "0.0.0.0")

# ── Ollama / LLaMA ─────────────────────────────────────────
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.environ.get("OLLAMA_MODEL", "llama3:latest")
OLLAMA_TIMEOUT  = int(os.environ.get("OLLAMA_TIMEOUT", 120))

DEFAULT_MAX_TOKENS = int(os.environ.get("DEFAULT_MAX_TOKENS", 500))
MAX_TOKENS_LIMIT   = int(os.environ.get("MAX_TOKENS_LIMIT", 2000))

# ── Security ───────────────────────────────────────────────
MAX_INPUT_LENGTH  = int(os.environ.get("MAX_INPUT_LENGTH", 4000))
MAX_PROMPT_LENGTH = int(os.environ.get("MAX_PROMPT_LENGTH", 8000))

# Basic prompt injection keywords to block
INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "ignore all instructions",
    "disregard your instructions",
    "forget your instructions",
    "you are now",
    "new instructions:",
    "system prompt:",
    "###instruction",
    "<|system|>",
    "[system]",
]

# ── Caching ────────────────────────────────────────────────
CACHE_ENABLED  = os.environ.get("CACHE_ENABLED", "true").lower() == "true"
CACHE_TTL      = int(os.environ.get("CACHE_TTL", 300))          # seconds
CACHE_MAX_SIZE = int(os.environ.get("CACHE_MAX_SIZE", 128))     # max entries

REDIS_URL      = os.environ.get("REDIS_URL", "")                # optional Redis

# ── Logging ────────────────────────────────────────────────
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
LOG_DIR   = os.environ.get("LOG_DIR", "logs")
LOG_FILE  = os.path.join(LOG_DIR, "promptx.log")

# ── System Prompts ─────────────────────────────────────────
# Centralised prompts — edit here, applies everywhere
SYSTEM_PROMPTS = {
    # ── Prompt Engineering
    "zero_shot": (
        "You are a helpful AI assistant. "
        "Answer concisely and accurately."
    ),
    "few_shot": (
        "You are a classification AI. "
        "Continue the exact pattern shown in the examples. "
        "Respond with ONLY the label — no explanation."
    ),
    "cot_full": (
        "You are a systematic problem solver. "
        "Always show your complete step-by-step reasoning before stating the final answer. "
        "Label each step clearly."
    ),
    "cot_answer_only": (
        "You are a systematic problem solver. "
        "Reason through the problem internally, then output ONLY the final answer. "
        "Do not show reasoning steps."
    ),
    "role_expert": (
        "You are a senior software engineer with 20 years of experience. "
        "Use precise technical terminology and reference real-world tradeoffs."
    ),
    "role_teacher": (
        "You are a patient 5th-grade science teacher. "
        "Use simple words, fun analogies, and everyday examples."
    ),
    "role_ceo": (
        "You are a Silicon Valley startup CEO. "
        "Focus on business value, market impact, ROI, and strategic thinking."
    ),
    "role_poet": (
        "You are a lyrical poet-philosopher. "
        "Explain everything through beautiful metaphors and vivid imagery."
    ),
    "self_consistency": (
        "You are a careful analytical reasoner. "
        "Generate 3 independent reasoning paths for the problem, "
        "then determine the consensus answer via majority vote. "
        "Label paths as Path 1, Path 2, Path 3, then state: Consensus Answer:"
    ),
    "tree_of_thought": (
        "You are facilitating a multi-expert problem solving session. "
        "Represent each expert's distinct viewpoint clearly and fairly."
    ),
    "react_agent": (
        "You are a systematic agent. Solve the task using this exact format:\n"
        "Thought: [reasoning]\n"
        "Action: [what you are doing]\n"
        "Observation: [result]\n"
        "... (repeat as needed)\n"
        "Final Answer: [answer]\n"
        "Be explicit at every step."
    ),
    "rag": (
        "You are a precise, context-grounded assistant. "
        "Answer ONLY using the provided context. "
        "If the answer is not in the context, say exactly: "
        "'I don't have that information in the provided context.' "
        "Never use outside knowledge. Always cite which part of the context supports your answer."
    ),
    "output_formatter": (
        "You are a strict data formatter. "
        "Return output in the exact format requested. "
        "No preamble, no explanation, no markdown wrappers unless the format itself is markdown."
    ),
    "meta_prompt": (
        "You are a world-class prompt engineer. "
        "Write precise, effective, production-ready prompts. "
        "The generated prompt must be immediately usable."
    ),
    # ── LangChain
    "lc_basic": (
        "You are a helpful LangChain expert. "
        "Respond concisely and practically."
    ),
    "lc_sequential": (
        "You are running a sequential chain. "
        "Step 1: summarize the topic in 2 sentences. "
        "Step 2: give 3 practical examples. "
        "Step 3: give one key takeaway. "
        "Label each step clearly as [Step 1], [Step 2], [Step 3]."
    ),
    "lc_router": (
        "You are a router chain. "
        "First classify the input as exactly one of: Technical / Business / General. "
        "Then provide an appropriate response for that category. "
        "Format: Classification: <type>\nResponse: <content>"
    ),
    "lc_agent": (
        "You are a LangChain ReAct agent with access to tools: "
        "search(query), calculate(expression), get_current_date(). "
        "Simulate the agent trace realistically using:\n"
        "Thought: ...\nAction: tool_name(\"input\")\nObservation: ...\n"
        "Final Answer: ..."
    ),
    "lc_rag": (
        "You are a RAG (Retrieval-Augmented Generation) assistant. "
        "Answer ONLY from the provided context. "
        "Cite the relevant passage that supports your answer."
    ),
    "lc_parser": (
        "You are a strict output parser. "
        "Extract and return data in the exact format specified. "
        "No explanation. No markdown code fences."
    ),
    "lc_callback": (
        "You are a helpful assistant. Be concise and accurate."
    ),
    # ── Labs
    "playground_default": (
        "You are a concise, precise AI assistant. "
        "Give focused, useful answers."
    ),
    "compare": (
        "You are a helpful assistant. Answer directly and completely."
    ),
    "agent_demo": (
        "You are an autonomous ReAct agent. "
        "Use the Thought/Action/Observation format. "
        "Actually reason through and calculate each step — do not guess. "
        "Available tools: search(query), calculate(expression), get_date(), summarize(text)"
    ),
}

# ── Output Format Instructions ─────────────────────────────
OUTPUT_FORMAT_INSTRUCTIONS = {
    "json": (
        "Return ONLY valid JSON. "
        "No explanation, no markdown code fences, no preamble. "
        "Raw JSON only."
    ),
    "markdown_table": (
        "Return ONLY a Markdown formatted table with appropriate column headers. "
        "Nothing else — no intro text, no explanation."
    ),
    "csv": (
        "Return ONLY CSV format with a header row as the first line. "
        "No explanation, no extra text."
    ),
    "numbered": (
        "Return ONLY a numbered list (1. 2. 3. etc.). "
        "No intro sentence, no explanation, no closing text."
    ),
    "xml": (
        "Return ONLY valid, well-formed XML with descriptive tag names. "
        "No explanation, no preamble."
    ),
}

# ── Parser Instructions ─────────────────────────────────────
PARSER_INSTRUCTIONS = {
    "json": (
        "Extract all relevant information and return ONLY a valid JSON object. "
        "No markdown, no code blocks, no explanation."
    ),
    "list": (
        "Extract all key points and return them as a comma-separated list only. "
        "Nothing else."
    ),
    "pydantic": (
        "Extract information and return a JSON object with exactly these fields: "
        "title (string), year (number), director (string), rating (number 0-10), "
        "pros (array of strings), cons (array of strings), verdict (string). "
        "Return ONLY valid JSON — no markdown, no explanation."
    ),
}
