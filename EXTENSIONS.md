# PromptX v2 — Extension Guide

## 1. Real RAG with FAISS or Chroma

Replace the simulated RAG with a true vector-search pipeline.

### Install
```bash
pip install langchain langchain-community faiss-cpu sentence-transformers
# or for Chroma:
pip install chromadb
```

### FAISS Implementation (services/rag_service.py)
```python
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings   import HuggingFaceEmbeddings
from langchain.text_splitter          import RecursiveCharacterTextSplitter
from langchain.schema                 import Document

embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
_vectorstore = None

def build_index(documents: list[str]) -> None:
    """Embed and index a list of document strings."""
    global _vectorstore
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    docs = [Document(page_content=d) for d in documents]
    chunks = splitter.split_documents(docs)
    _vectorstore = FAISS.from_documents(chunks, embeddings)

def retrieve(query: str, k: int = 4) -> list[str]:
    """Return top-k relevant chunks for a query."""
    if _vectorstore is None:
        raise RuntimeError("Index not built. Call build_index() first.")
    results = _vectorstore.similarity_search(query, k=k)
    return [r.page_content for r in results]
```

### Chroma (persistent) Implementation
```python
import chromadb
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings   import HuggingFaceEmbeddings

embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

def get_chroma_store(persist_dir: str = "./chroma_db"):
    return Chroma(
        persist_directory=persist_dir,
        embedding_function=embeddings,
    )
```

### Wire into the RAG route (routes/langchain_routes.py)
```python
from services.rag_service import build_index, retrieve

@langchain_bp.route("/lc-rag-real", methods=["POST"])
def lc_rag_real():
    data  = request.get_json()
    docs  = data.get("docs", [])     # list of document strings
    query = data.get("query", "")

    build_index(docs)
    chunks = retrieve(query, k=3)
    context = "\n\n---\n\n".join(chunks)

    result = call_llama(
        system_prompt=SYSTEM_PROMPTS["rag"],
        user_prompt=build_rag_prompt(context, query),
    )
    return jsonify({"result": result["text"], "sources": chunks})
```

---

## 2. LangGraph Multi-Agent Workflows

Build stateful, cyclical agent graphs that go beyond simple ReAct loops.

### Install
```bash
pip install langgraph langchain langchain-community
```

### Basic LangGraph Agent (services/langgraph_service.py)
```python
from typing import TypedDict, Annotated
from langgraph.graph  import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_core.messages import HumanMessage, AIMessage
import operator

# ── State definition ──────────────────────────────────────
class AgentState(TypedDict):
    messages: Annotated[list, operator.add]
    iteration: int

# ── Nodes ─────────────────────────────────────────────────
def call_model(state: AgentState) -> AgentState:
    """Node: call the LLM."""
    messages = state["messages"]
    # Use your LLM here (Ollama via LangChain OllamaChat, etc.)
    response = llm.invoke(messages)
    return {"messages": [response], "iteration": state["iteration"] + 1}

def should_continue(state: AgentState) -> str:
    """Edge: decide whether to loop or stop."""
    last = state["messages"][-1]
    # Stop if model gave a final answer or hit max iterations
    if state["iteration"] >= 5:
        return "end"
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    return "end"

# ── Build Graph ───────────────────────────────────────────
def build_agent_graph(tools: list):
    tool_node = ToolNode(tools)

    graph = StateGraph(AgentState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", tool_node)

    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "agent")

    return graph.compile()

# ── Run ───────────────────────────────────────────────────
def run_graph_agent(task: str, tools: list) -> str:
    app   = build_agent_graph(tools)
    state = app.invoke({
        "messages":  [HumanMessage(content=task)],
        "iteration": 0,
    })
    return state["messages"][-1].content
```

### Multi-Agent (Supervisor pattern)
```python
from langgraph.graph import StateGraph
from langchain_core.messages import HumanMessage

# Each specialist agent is a node
# The supervisor decides which agent to invoke next

class SupervisorState(TypedDict):
    messages: list
    next_agent: str   # "researcher" | "coder" | "writer" | "end"

def supervisor_node(state):
    """Decide which agent handles the next step."""
    ...

def researcher_node(state):
    """Search and gather information."""
    ...

def writer_node(state):
    """Synthesize and write the final answer."""
    ...

graph = StateGraph(SupervisorState)
graph.add_node("supervisor",  supervisor_node)
graph.add_node("researcher",  researcher_node)
graph.add_node("writer",      writer_node)
# Add conditional edges from supervisor to each agent...
```

---

## 3. Ollama Model Management API

Extend `services/llm_service.py` with model management:

```python
def pull_model(model_name: str) -> dict:
    """Pull a model from Ollama registry."""
    r = requests.post(
        f"{OLLAMA_BASE_URL}/api/pull",
        json={"name": model_name},
        stream=True, timeout=600
    )
    return {"status": "pulling", "model": model_name}

def list_models() -> list[str]:
    r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
    return [m["name"] for m in r.json().get("models", [])]

def delete_model(model_name: str) -> dict:
    r = requests.delete(
        f"{OLLAMA_BASE_URL}/api/delete",
        json={"name": model_name}, timeout=10
    )
    return {"deleted": model_name}
```

---

## 4. Streaming Responses (SSE)

Add real-time token streaming from Ollama to the browser:

```python
# In routes/labs_routes.py
from flask import Response, stream_with_context
import json

@labs_bp.route("/api/stream", methods=["POST"])
def stream_response():
    data   = request.get_json()
    prompt = data.get("prompt", "")

    def generate():
        payload = {
            "model": OLLAMA_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        with requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload, stream=True, timeout=120
        ) as r:
            for line in r.iter_lines():
                if line:
                    chunk = json.loads(line)
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        yield f"data: {json.dumps({'token': token})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

Frontend (JavaScript):
```javascript
const evtSource = new EventSource("/api/stream?prompt=...");
evtSource.onmessage = (e) => {
  if (e.data === "[DONE]") { evtSource.close(); return; }
  const { token } = JSON.parse(e.data);
  document.getElementById("response").textContent += token;
};
```
