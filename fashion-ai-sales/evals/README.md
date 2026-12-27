# Evaluation Suite (`G1–G9`)

Organized into `datasets/`, `suites/`, `reports/`, and a shared `common.py` helper module.

## Structure

```text
evals/
├── common.py            # Shared paths, JSON/JSONL helpers, ScriptedRouter mock
├── run_all.py           # Unified runner (--mode offline|live, --suite all|core|g1..g9)
├── datasets/            # Versioned JSONL test sets
│   ├── agent-e2e.jsonl
│   ├── evaluator-calibration.jsonl
│   ├── rag-groundedness.jsonl
│   ├── skill-triggers.jsonl
│   └── tool-cases.jsonl
├── suites/              # Executable eval scripts grouped by module
│   ├── g1_effort_sweep.py
│   ├── g2_skill.py
│   ├── g3_tool_mcp.py
│   ├── g3_tool_selection.py
│   ├── g4_agent_e2e.py
│   ├── g4_multi_trial.py
│   ├── g5_multi_vs_single.py
│   ├── g6_evaluator_loop.py
│   ├── g6_calibrate_evaluator.py
│   ├── g7_workflow.py
│   ├── g8_harness.py
│   └── g9_rag.py
└── reports/             # Generated JSON/Markdown reports (including suite-summary.*)
```

## Quick Commands

Run from `fashion-ai-sales/`:

```bash
# Full offline verification (pytest + frontend build + G1–G9 deterministic evals)
apps/backend/.venv/bin/python evals/run_all.py --mode offline

# Full offline + live LLM evaluation against .env endpoints
apps/backend/.venv/bin/python evals/run_all.py --mode live

# Single module
apps/backend/.venv/bin/python evals/run_all.py --suite g9
```

Submission documents and exported evidence logs live in [`../../submissions/`](../../submissions/README.md).
