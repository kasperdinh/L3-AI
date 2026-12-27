"""Shared paths, JSON/JSONL I/O helpers, and deterministic mocks for eval suites."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

EVALS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = EVALS_DIR.parent
BACKEND_DIR = PROJECT_ROOT / "apps" / "backend"
FRONTEND_DIR = PROJECT_ROOT / "apps" / "frontend"
REPO_ROOT = PROJECT_ROOT.parent

DATASETS_DIR = EVALS_DIR / "datasets"
SUITES_DIR = EVALS_DIR / "suites"
REPORTS_DIR = EVALS_DIR / "reports"
SUBMISSIONS_DIR = REPO_ROOT / "submissions"


def bootstrap_paths() -> None:
    """Ensure backend, project root, and evals/ are importable regardless of cwd."""
    for p in (BACKEND_DIR, PROJECT_ROOT, EVALS_DIR):
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class ScriptedRouter:
    """Deterministic LLM router mock for offline harness and workflow evaluations."""

    def __init__(self, scripts: Dict[str, List[Any]]) -> None:
        self.scripts = {k: list(v) for k, v in scripts.items()}

    def get_for_agent(self, agent_name: str, fallback_tier: str = "fast") -> Any:
        scripts = self.scripts

        class _Client:
            model = f"mock-{agent_name}"

            def complete(
                self,
                system_prompt: str,
                messages: List[Any],
                tools: Any = None,
                tool_choice: str = "auto",
                temperature: float = 0.0,
                max_tokens: int = 1024,
            ) -> Any:
                queue = scripts.get(agent_name, [])
                if not queue:
                    from app.llm.types import LLMResponse, Usage

                    return LLMResponse(stop_reason="end_turn", content="OK", usage=Usage(10, 5), model=self.model)
                resp = queue.pop(0)
                if not resp.model:
                    resp.model = self.model
                return resp

        return _Client()
