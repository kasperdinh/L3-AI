# L3-AI

Monorepo for Mini AI Sales & Advisory (`fashion-ai-sales/`), supporting docs and evaluations (`submissions/`), and study notes (`theory/`).

Live demo: [https://l3-ai.dinhnhatbao.com](https://l3-ai.dinhnhatbao.com)

## Layout

```text
L3-AI/
├── fashion-ai-sales/   # FastAPI backend, React frontend, multi-agent harness, MCP server, RAG, evals
├── submissions/        # Design docs, evaluation outputs, and checkpoint submissions
└── theory/             # Study notes (L2c -> L3a roadmap & deep dives)
```

- Architecture details, API endpoints, and demo flows live in [fashion-ai-sales/README.md](fashion-ai-sales/README.md).
- Study notes start at [theory/README.md](theory/README.md).
- `submissions/` sits outside `fashion-ai-sales/docs/` so RAG skips reports when indexing store policies.

## Local setup

Requires Python 3.9+ and Node.js.

1. Copy the env template and fill in your LLM keys:

```bash
cd fashion-ai-sales
cp .env.example .env
```

2. Start the backend:

```bash
cd fashion-ai-sales/apps/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.db.seed
.venv/bin/uvicorn app.main:app --reload --port 8000
```

3. Start the frontend in a second terminal:

```bash
cd fashion-ai-sales/apps/frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Testing and evals

Run backend tests and build the frontend:

```bash
cd fashion-ai-sales/apps/backend && .venv/bin/pytest -v
cd fashion-ai-sales/apps/frontend && npm run build
```

Evaluation suites live in `fashion-ai-sales/evals/` (`datasets/`, `suites/`, `reports/`, `run_all.py`). Run the full offline suite or a single module from `fashion-ai-sales/`:

```bash
cd fashion-ai-sales && apps/backend/.venv/bin/python evals/run_all.py --mode offline
cd fashion-ai-sales && apps/backend/.venv/bin/python evals/run_all.py --suite g9
```

Inspect the MCP server:

```bash
cd fashion-ai-sales && npx @modelcontextprotocol/inspector ./apps/backend/.venv/bin/python ./mcp_server/server.py
```

## Security

Keep API keys in your local `.env` file and out of git. `.mcp.json` stores no hardcoded secrets.
