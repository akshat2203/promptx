# ⚡ PromptX v2 — Learn. Prompt. Build.

> Production-ready Flask + Ollama (Llama 3) AI learning platform.
> No external API calls. Runs 100% locally.

---

## 🏗 Architecture

```
promptx-v2/
├── app.py                    ← Entry point, logging, blueprint registration
├── config/
│   └── settings.py           ← All env vars, system prompts, constants
├── routes/
│   ├── prompt_routes.py      ← 10 prompt engineering technique endpoints
│   ├── langchain_routes.py   ← 7 LangChain topic endpoints
│   └── labs_routes.py        ← Playground, compare, agent demo, health
├── services/
│   └── llm_service.py        ← Ollama/Llama3 + TTL cache + health check
├── utils/
│   ├── decorators.py         ← @handle_errors, @require_json, @log_llm_call
│   └── helpers.py            ← Sanitization, injection guard, RAG builder
├── templates/                ← Jinja2 HTML templates
├── static/
│   ├── css/style.css
│   └── js/main.js
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── EXTENSIONS.md             ← Real RAG, LangGraph, streaming guides
```

---

## ⚡ Quick Start (Local)

### 1. Install Ollama & pull Llama 3
```bash
# Install Ollama: https://ollama.com
ollama pull llama3
ollama serve          # starts on http://localhost:11434
```

### 2. Setup Python environment
```bash
git clone https://github.com/YOUR_USERNAME/promptx.git
cd promptx

python -m venv venv
source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment
```bash
cp .env.example .env
# Edit .env → set SECRET_KEY (required)
```

### 4. Run
```bash
python app.py
# Open http://localhost:5000
```

---

## 🐳 Docker (Recommended)

```bash
cp .env.example .env
# Edit .env → set SECRET_KEY

docker-compose up --build

# Pull Llama 3 inside the Ollama container:
docker exec -it promptx-ollama ollama pull llama3
```

App: http://localhost:5000
Ollama: http://localhost:11434

---

## 🔧 Switching Models

Edit `.env`:
```
OLLAMA_MODEL=llama3          # default
OLLAMA_MODEL=mistral         # lighter, faster
OLLAMA_MODEL=llama3:70b      # larger, smarter
OLLAMA_MODEL=codellama       # code-focused
OLLAMA_MODEL=phi3            # very lightweight
```

Pull the model first:
```bash
ollama pull mistral
```

---

## 📡 API Reference

### Health
```
GET  /api/health           → Ollama status + loaded models
POST /api/cache/clear      → Flush response cache
```

### Prompt Engineering
```
POST /api/zero-shot        { task, input }
POST /api/few-shot         { examples, input }
POST /api/cot              { input, show_steps? }
POST /api/cot-without      { input }
POST /api/role             { role, input, custom_role? }
POST /api/self-consistency { input }
POST /api/tree-of-thought  { input }
POST /api/react            { input }
POST /api/rag              { context, question }
POST /api/output-format    { format_type, input }
POST /api/meta-prompt      { input }
```

### LangChain
```
POST /api/lc-chain         { chain_type, input }
POST /api/lc-template      { template, var1, var2, var3 }
POST /api/memory-chat      { message, history[] }
POST /api/lc-agent         { input }
POST /api/lc-rag           { docs, query }
POST /api/lc-parser        { parser_type, input }
POST /api/lc-callback      { input }
```

### Labs
```
POST /api/playground       { technique, system, prompt, max_tokens }
POST /api/compare          { side, prompt }
POST /api/agent            { task }
```

---

## 🔒 Security Features

- `SECRET_KEY` is **required** — app refuses to start without it
- All user inputs sanitized and length-limited
- Basic prompt injection detection
- Security headers on all responses (X-Frame-Options, X-XSS-Protection, etc.)
- API key never exposed (no external API — Ollama runs locally)

---

## 🚀 Performance Features

- **TTL in-memory cache** — identical prompts served instantly
- **Optional Redis** — set `REDIS_URL` in `.env`
- **Latency tracking** — every response includes ms timing
- **Token estimation** — approximate token count returned per response
- Self-consistency and agent routes bypass cache intentionally

---

## 📄 License

MIT — free to use, modify, and share.

⭐ Star the repo if PromptX helped you!
