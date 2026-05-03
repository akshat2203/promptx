// ============================================================
//  PromptX v2 — Frontend JS
//  All AI calls go to Flask backend (Ollama/Llama3 server-side)
// ============================================================

/* ── Helpers ─────────────────────────────────────────────── */

function setResponse(id, text, state) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = text;
  el.className = "response-box" + (state ? " " + state : "");
}

function setSpin(id, show) {
  const el = document.getElementById(id);
  if (el) el.style.display = show ? "inline-block" : "none";
}

function val(id) {
  const el = document.getElementById(id);
  return el ? el.value : "";
}

function setMeta(id, meta) {
  const el = document.getElementById(id);
  if (!el || !meta) return;
  const cached = meta.cached ? " ⚡cached" : "";
  el.textContent = `model: ${meta.model} · ~${meta.tokens} tokens · ${meta.latency}s${cached}`;
}

async function postJSON(url, body) {
  const res = await fetch(url, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* ── Generic lab dispatcher ──────────────────────────────── */

async function runLab(lessonId) {
  const handlers = {
    "zero-shot":        runZeroShot,
    "few-shot":         runFewShot,
    "cot":              runCoT,
    "cot-without":      runCoTWithout,
    "role":             runRole,
    "self-consistency": runSelfConsistency,
    "tree-of-thought":  runToT,
    "react":            runReAct,
    "rag":              runRAG,
    "output-format":    runOutputFormat,
    "meta-prompt":      runMetaPrompt,
    "lc-chains":        runLCChains,
    "lc-prompts":       runLCTemplate,
    "lc-tools":         runLCAgent,
    "lc-rag":           runLCRAG,
    "lc-parsers":       runLCParser,
    "lc-callbacks":     runLCCallback,
    "playground":       runPlayground,
  };
  const fn = handlers[lessonId];
  if (fn) fn();
  else console.warn("No handler for lesson:", lessonId);
}

/* ── Generic wrapper to reduce boilerplate ───────────────── */

async function runWithSpin(spinId, responseId, apiFn, metaId) {
  setSpin(spinId, true);
  setResponse(responseId, "⏳ Thinking...", "loading");
  try {
    const data = await apiFn();
    setResponse(responseId, data.result, "has-content");
    if (metaId) setMeta(metaId, data.meta);
    return data;
  } catch (err) {
    setResponse(responseId, "⚠️ " + err.message, "has-content");
  } finally {
    setSpin(spinId, false);
  }
}

/* ════════════════════════════════════════════════════════════
   PROMPT ENGINEERING
════════════════════════════════════════════════════════════ */

function runZeroShot() {
  runWithSpin("zero-shot-spin", "zero-shot-response",
    () => postJSON("/api/zero-shot", { task: val("zs-task"), input: val("zs-input") }),
    "zero-shot-meta"
  );
}

function runFewShot() {
  runWithSpin("few-shot-spin", "few-shot-response",
    () => postJSON("/api/few-shot", { examples: val("fs-examples"), input: val("fs-input") }),
    "few-shot-meta"
  );
}

function runCoT() {
  runWithSpin("cot-spin", "cot-response",
    () => postJSON("/api/cot", { input: val("cot-input"), show_steps: true }),
    "cot-meta"
  );
}

function runCoTWithout() {
  runWithSpin("cot-spin", "cot-response",
    () => postJSON("/api/cot-without", { input: val("cot-input") }),
    "cot-meta"
  );
}

function runRole() {
  runWithSpin("role-spin", "role-response",
    () => postJSON("/api/role", {
      role: val("role-select"), input: val("role-input"), custom_role: val("custom-role")
    }),
    "role-meta"
  );
}

function runSelfConsistency() {
  runWithSpin("self-consistency-spin", "self-consistency-response",
    () => postJSON("/api/self-consistency", { input: val("sc-input") }),
    "self-consistency-meta"
  );
}

function runToT() {
  runWithSpin("tree-of-thought-spin", "tree-of-thought-response",
    () => postJSON("/api/tree-of-thought", { input: val("tot-input") }),
    "tree-of-thought-meta"
  );
}

function runReAct() {
  runWithSpin("react-spin", "react-response",
    () => postJSON("/api/react", { input: val("react-input") }),
    "react-meta"
  );
}

function runRAG() {
  runWithSpin("rag-spin", "rag-response",
    () => postJSON("/api/rag", { context: val("rag-context"), question: val("rag-question") }),
    "rag-meta"
  );
}

function runOutputFormat() {
  runWithSpin("output-format-spin", "output-format-response",
    () => postJSON("/api/output-format", { format_type: val("format-type"), input: val("format-input") }),
    "output-format-meta"
  );
}

function runMetaPrompt() {
  runWithSpin("meta-prompt-spin", "meta-prompt-response",
    () => postJSON("/api/meta-prompt", { input: val("meta-input") }),
    "meta-prompt-meta"
  );
}

/* ════════════════════════════════════════════════════════════
   LANGCHAIN LABS
════════════════════════════════════════════════════════════ */

function runLCChains() {
  runWithSpin("lc-chains-spin", "lc-chains-response",
    () => postJSON("/api/lc-chain", { chain_type: val("lc-chain-type"), input: val("lc-chain-input") }),
    "lc-chains-meta"
  );
}

async function runLCTemplate() {
  setSpin("lc-prompts-spin", true);
  setResponse("lc-prompts-response", "⏳ Filling template...", "loading");
  try {
    const data = await postJSON("/api/lc-template", {
      template: val("pt-template"),
      var1: val("pt-var1"), var2: val("pt-var2"), var3: val("pt-var3"),
    });
    setResponse("lc-prompts-response",
      "[Filled Template]\n" + data.filled + "\n\n[Response]\n" + data.result,
      "has-content"
    );
    setMeta("lc-prompts-meta", data.meta);
  } catch (err) {
    setResponse("lc-prompts-response", "⚠️ " + err.message, "has-content");
  }
  setSpin("lc-prompts-spin", false);
}

/* ── Memory Chat ─────────────────────────────────────────── */
let memoryChatHistory = [];

async function sendMemoryChat() {
  const input = val("memory-input").trim();
  if (!input) return;
  document.getElementById("memory-input").value = "";

  const log = document.getElementById("memory-chat-log");
  log.innerHTML += `<div style="color:#a78bfa;margin-bottom:6px"><strong>You:</strong> ${escapeHtml(input)}</div>`;
  setSpin("memory-spin", true);

  try {
    const data = await postJSON("/api/memory-chat", { message: input, history: memoryChatHistory });
    memoryChatHistory = data.history;
    log.innerHTML += `<div style="color:#94a3b8;margin-bottom:10px;padding:8px;background:#0d0d1a;border-radius:6px">
      <strong style="color:#4ade80">AI:</strong> ${escapeHtml(data.reply)}
      <span style="float:right;font-size:10px;color:#475569">${data.meta ? data.meta.latency + "s" : ""}</span>
    </div>`;
    log.scrollTop = log.scrollHeight;
  } catch (err) {
    log.innerHTML += `<div style="color:#f87171">⚠️ ${escapeHtml(err.message)}</div>`;
  }
  setSpin("memory-spin", false);
}

function clearMemoryChat() {
  memoryChatHistory = [];
  const log = document.getElementById("memory-chat-log");
  if (log) log.innerHTML = '<div style="color:#475569;font-size:12px;text-align:center;padding:20px">Memory cleared.</div>';
}

function runLCAgent() {
  runWithSpin("lc-tools-spin", "lc-tools-response",
    () => postJSON("/api/lc-agent", { input: val("lc-tools-input") }),
    "lc-tools-meta"
  );
}

function runLCRAG() {
  runWithSpin("lc-rag-spin", "lc-rag-response",
    () => postJSON("/api/lc-rag", { docs: val("lc-rag-docs"), query: val("lc-rag-query") }),
    "lc-rag-meta"
  );
}

function runLCParser() {
  runWithSpin("lc-parsers-spin", "lc-parsers-response",
    () => postJSON("/api/lc-parser", { parser_type: val("parser-type"), input: val("lc-parser-input") }),
    "lc-parsers-meta"
  );
}

async function runLCCallback() {
  const logEl = document.getElementById("lc-callbacks-log");
  setSpin("lc-callbacks-spin", true);
  setResponse("lc-callbacks-response", "⏳ Running...", "loading");
  if (logEl) logEl.innerHTML = "";
  try {
    const data = await postJSON("/api/lc-callback", { input: val("lc-cb-input") });
    if (data.log && logEl) {
      data.log.forEach(e => {
        logEl.innerHTML += `<div class="log-line ${e.cls}">▸ ${escapeHtml(e.msg)}</div>`;
      });
      logEl.scrollTop = logEl.scrollHeight;
    }
    setResponse("lc-callbacks-response", data.result, "has-content");
    setMeta("lc-callbacks-meta", data.meta);
  } catch (err) {
    setResponse("lc-callbacks-response", "⚠️ " + err.message, "has-content");
  }
  setSpin("lc-callbacks-spin", false);
}

/* ════════════════════════════════════════════════════════════
   AI LABS
════════════════════════════════════════════════════════════ */

async function runPlayground() {
  setSpin("playground-spin", true);
  setResponse("playground-response", "⏳ Running...", "loading");
  const metaEl = document.getElementById("pg-meta");
  if (metaEl) metaEl.textContent = "";
  try {
    const data = await postJSON("/api/playground", {
      technique:  val("pg-technique"),
      system:     val("pg-system"),
      prompt:     val("pg-prompt"),
      max_tokens: parseInt(val("pg-tokens")) || 400,
    });
    setResponse("playground-response", data.result, "has-content");
    if (metaEl && data.meta) {
      const m = data.meta;
      metaEl.textContent = `model: ${m.model} · ~${m.tokens} tokens · ${m.latency}s${m.cached ? " ⚡cached" : ""}`;
    }
  } catch (err) {
    setResponse("playground-response", "⚠️ " + err.message, "has-content");
  }
  setSpin("playground-spin", false);
}

function clearPlayground() {
  setResponse("playground-response", "Response will appear here...");
  const metaEl = document.getElementById("pg-meta");
  if (metaEl) metaEl.textContent = "";
}

async function runCompare(side) {
  setSpin(`compare-${side}-spin`, true);
  setResponse(`compare-${side}-out`, "⏳ Running...", "loading");
  try {
    const data = await postJSON("/api/compare", { side, prompt: val(`cmp-${side}`) });
    setResponse(`compare-${side}-out`, data.result, "has-content");
  } catch (err) {
    setResponse(`compare-${side}-out`, "⚠️ " + err.message, "has-content");
  }
  setSpin(`compare-${side}-spin`, false);
}

async function runBothCompare() {
  setSpin("compare-both-spin", true);
  await Promise.all([runCompare("a"), runCompare("b")]);
  setSpin("compare-both-spin", false);
}

async function runAgent() {
  const traceEl = document.getElementById("agent-trace");
  setSpin("agent-spin", true);
  setResponse("agent-final", "⏳ Agent running...", "loading");
  if (traceEl) traceEl.innerHTML = '<div class="log-line thought">Thought: Analyzing task...</div>';

  try {
    const data = await postJSON("/api/agent", { task: val("agent-task") });
    if (traceEl && data.trace) {
      traceEl.innerHTML = "";
      data.trace.forEach(line => {
        traceEl.innerHTML += `<div class="log-line ${line.cls}">${escapeHtml(line.msg)}</div>`;
      });
      traceEl.scrollTop = traceEl.scrollHeight;
    }
    setResponse("agent-final", data.final || "No final answer.", "has-content");
  } catch (err) {
    if (traceEl) traceEl.innerHTML += `<div class="log-line thought">❌ ${escapeHtml(err.message)}</div>`;
    setResponse("agent-final", "⚠️ " + err.message, "has-content");
  }
  setSpin("agent-spin", false);
}

function loadAgentPreset() {
  const presets = {
    math:     "Calculate compound interest on $10,000 at 7% annually for 20 years. Explain what this means for long-term investing.",
    research: "Compare Python vs JavaScript for building AI applications. Give pros, cons, and a recommendation.",
    plan:     "Create a 7-day ML learning plan for a beginner, with daily topics and resources.",
    custom:   "",
  };
  const v  = val("agent-preset");
  const ta = document.getElementById("agent-task");
  if (v !== "custom" && ta) ta.value = presets[v];
}

/* ── UI helpers ──────────────────────────────────────────── */
function toggleCustomRole() {
  const sel = document.getElementById("role-select");
  const div = document.getElementById("custom-role-div");
  if (div) div.style.display = sel && sel.value === "custom" ? "block" : "none";
}

/* ── Health check on load ────────────────────────────────── */
async function checkHealth() {
  const banner = document.getElementById("health-banner");
  if (!banner) return;
  try {
    const res  = await fetch("/api/health");
    const data = await res.json();
    if (data.status === "ok" && data.model_loaded) {
      banner.style.display = "none";
    } else if (data.status === "ok" && !data.model_loaded) {
      banner.textContent = `⚠️ Ollama is running but model "${data.active_model}" is not loaded. Run: ollama pull ${data.active_model}`;
      banner.style.background = "#2d1d07";
      banner.style.color = "#fcd34d";
    } else {
      banner.textContent = `🔴 Ollama not reachable at ${data.ollama_url}. Run: ollama serve`;
    }
  } catch {
    if (banner) banner.textContent = "🔴 Cannot reach server. Is Flask running?";
  }
}

window.addEventListener("DOMContentLoaded", checkHealth);

document.addEventListener("keydown", e => {
  if (e.key === "Enter" && document.activeElement?.id === "memory-input") {
    sendMemoryChat();
  }
});
