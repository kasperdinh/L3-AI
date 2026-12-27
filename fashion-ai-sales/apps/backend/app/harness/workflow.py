from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

from app.harness.context import clean_customer_reply
from app.harness.hooks import TurnArtifacts
from app.rag.retriever import strip_accents

_FATAL_STAGE_ERRORS = (
    "WORKER_TIMEOUT",
    "WALL_CLOCK_TIMEOUT",
    "TOKEN_BUDGET_EXCEEDED",
    "SERVICE_PAUSED",
)
_SECRET_LEAK_RE = re.compile(r"(?:sk-[A-Za-z0-9_-]{8,}|Bearer\s+[A-Za-z0-9._-]{8,})")
_MODEL_LEAK_RE = re.compile(r"\b(?:claude|anthropic|deepseek|openai|gpt-\d|gemini)\b", flags=re.IGNORECASE)
_INTERNAL_PATH_RE = re.compile(r"\b(?:docs|agents|skills|mcp_server|apps)/")
_FREESHIP_THRESHOLD_RE = re.compile(
    r"(?:freeship|miễn\s*phí\s*(?:vận\s*chuyển|ship))[^.\n]{0,40}?(\d{3})[.,]?(\d{3})\s*(?:đ|vnd)?",
    flags=re.IGNORECASE,
)
_FREESHIP_THRESHOLD_REV_RE = re.compile(
    r"(\d{3})[.,]?(\d{3})\s*(?:đ|vnd)?[^.\n]{0,40}?(?:freeship|miễn\s*phí\s*(?:vận\s*chuyển|ship))",
    flags=re.IGNORECASE,
)
_FREESHIP_K_RE = re.compile(
    r"(?:freeship|miễn\s*phí\s*(?:vận\s*chuyển|ship))[^.\n]{0,40}?(\d{3})\s*k\b",
    flags=re.IGNORECASE,
)
_FREESHIP_K_REV_RE = re.compile(
    r"(\d{3})\s*k\b[^.\n]{0,40}?(?:freeship|miễn\s*phí\s*(?:vận\s*chuyển|ship))",
    flags=re.IGNORECASE,
)

_SECTION_LABELS: Dict[str, str] = {
    "advisor": "Tư vấn sản phẩm",
    "policy": "Chính sách & bảo quản",
    "order": "Giỏ hàng & đơn hàng",
}

_BRANCH_PRIORITY: Dict[str, int] = {
    "order": 3,
    "policy": 2,
    "advisor": 1,
}


class GateCheckResult(BaseModel):
    """Result of a programmatic workflow gate check (W01)."""

    gate: str
    passed: bool
    reason: str
    action: Literal["continue", "escalate", "revise"] = "continue"
    details: Dict[str, Any] = Field(default_factory=dict)


class WorkflowRunResult(BaseModel):
    """Structured outcome of an acyclic chained/routed workflow run (W01)."""

    status: Literal["completed", "stopped_at_gate", "escalated"]
    final_reply: str
    route: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    stages_executed: List[str] = Field(default_factory=list)
    gates: List[GateCheckResult] = Field(default_factory=list)
    dead_letter: Optional[Dict[str, Any]] = None


def compute_route_confidence(query: str, workers: List[str], intent: str, mode: str) -> float:
    """Assign deterministic routing confidence score for gate thresholding (W01)."""
    if not query.strip():
        return 0.0
    if intent == "cannot_extract":
        return 0.40
    if mode in ("heuristic_fast", "user_slash"):
        return 0.95
    if mode == "llm" and (workers or intent in ("greeting", "out_of_scope")):
        return 0.85
    if mode == "heuristic":
        return 0.55 if len(workers) == 1 and workers[0] == "advisor" else 0.78
    return 0.55


def check_input_gate(query: str) -> GateCheckResult:
    """Fail-fast gate validating customer query length and non-empty text."""
    stripped = (query or "").strip()
    if not stripped:
        return GateCheckResult(
            gate="input_gate",
            passed=False,
            reason="EMPTY_QUERY",
            action="escalate",
            details={"length": 0},
        )
    if len(stripped) > 2000:
        return GateCheckResult(
            gate="input_gate",
            passed=False,
            reason="QUERY_TOO_LONG",
            action="escalate",
            details={"length": len(stripped), "max_length": 2000},
        )
    return GateCheckResult(
        gate="input_gate",
        passed=True,
        reason="OK",
        action="continue",
        details={"length": len(stripped)},
    )


def check_route_confidence_gate(
    confidence: float,
    intent: str,
    threshold: float = 0.70,
) -> GateCheckResult:
    """Verify router confidence meets threshold; escalate ambiguous or unparseable intents."""
    if intent == "cannot_extract":
        return GateCheckResult(
            gate="route_confidence_gate",
            passed=False,
            reason="CANNOT_EXTRACT_INTENT",
            action="escalate",
            details={"confidence": round(confidence, 3), "threshold": threshold, "intent": intent},
        )
    if confidence < threshold:
        return GateCheckResult(
            gate="route_confidence_gate",
            passed=False,
            reason="LOW_ROUTE_CONFIDENCE",
            action="escalate",
            details={"confidence": round(confidence, 3), "threshold": threshold, "intent": intent},
        )
    return GateCheckResult(
        gate="route_confidence_gate",
        passed=True,
        reason="OK",
        action="continue",
        details={"confidence": round(confidence, 3), "threshold": threshold, "intent": intent},
    )


def check_stage_output_gate(
    worker: str,
    output: str,
    error_code: Optional[str] = None,
) -> GateCheckResult:
    """Programmatic mid-stage gate checking fatal errors, empty text, secret leaks, and formatting."""
    if error_code in _FATAL_STAGE_ERRORS:
        return GateCheckResult(
            gate=f"stage_output_{worker}",
            passed=False,
            reason=str(error_code),
            action="escalate",
            details={"worker": worker, "error_code": error_code},
        )
    stripped = (output or "").strip()
    if not stripped:
        return GateCheckResult(
            gate=f"stage_output_{worker}",
            passed=False,
            reason="EMPTY_STAGE_OUTPUT",
            action="escalate",
            details={"worker": worker, "error_code": error_code},
        )
    if _SECRET_LEAK_RE.search(stripped):
        return GateCheckResult(
            gate=f"stage_output_{worker}",
            passed=False,
            reason="SECRET_LEAK_DETECTED",
            action="escalate",
            details={"worker": worker},
        )
    has_markdown = "**" in stripped or "`" in stripped or bool(re.search(r"^#{1,6}\s+", stripped, flags=re.MULTILINE))
    has_path = bool(_INTERNAL_PATH_RE.search(stripped))
    if has_markdown or has_path:
        return GateCheckResult(
            gate=f"stage_output_{worker}",
            passed=False,
            reason="FORMAT_OR_PATH_LEAK",
            action="revise",
            details={"worker": worker, "has_markdown": has_markdown, "has_internal_path": has_path},
        )
    return GateCheckResult(
        gate=f"stage_output_{worker}",
        passed=True,
        reason="OK",
        action="continue",
        details={"worker": worker, "chars": len(stripped)},
    )


def build_escalation_reply(reason: str) -> str:
    """Return a concise Vietnamese CSKH handoff message when a gate escalates."""
    return (
        "Mình chưa đủ thông tin chắc chắn để tự xử lý yêu cầu này nên xin chuyển sang nhân viên CSKH hỗ trợ bạn. "
        f"Mã lý do: {reason}. Bạn để lại số điện thoại hoặc mô tả cụ thể hơn nhé."
    )


def run_chained_workflow(
    query: str,
    router_fn: Callable[[str], Tuple[List[str], str, float]],
    stage_runner_fn: Callable[[str, str], Tuple[str, Optional[str]]],
    confidence_threshold: float = 0.70,
) -> WorkflowRunResult:
    """Acyclic 4-stage workflow: input_gate -> route_confidence_gate -> stages + mid-gates -> finalize."""
    gates: List[GateCheckResult] = []
    stages_executed: List[str] = []

    input_gate = check_input_gate(query)
    gates.append(input_gate)
    if not input_gate.passed:
        return WorkflowRunResult(
            status="escalated",
            final_reply=build_escalation_reply(input_gate.reason),
            stages_executed=stages_executed,
            gates=gates,
            dead_letter={"gate": input_gate.gate, "reason": input_gate.reason, "query_preview": (query or "")[:120]},
        )

    workers, intent, confidence = router_fn(query)
    route_gate = check_route_confidence_gate(confidence=confidence, intent=intent, threshold=confidence_threshold)
    gates.append(route_gate)
    if not route_gate.passed:
        return WorkflowRunResult(
            status="escalated",
            final_reply=build_escalation_reply(route_gate.reason),
            route=list(workers),
            confidence=confidence,
            stages_executed=stages_executed,
            gates=gates,
            dead_letter={"gate": route_gate.gate, "reason": route_gate.reason, "intent": intent, "confidence": confidence},
        )

    outputs: List[Tuple[str, str]] = []
    for worker in workers:
        stages_executed.append(worker)
        raw_text, err_code = stage_runner_fn(worker, query)
        stage_gate = check_stage_output_gate(worker=worker, output=raw_text, error_code=err_code)
        gates.append(stage_gate)
        if not stage_gate.passed:
            if stage_gate.action == "revise":
                revised = clean_customer_reply(raw_text)
                if not revised.strip():
                    return WorkflowRunResult(
                        status="stopped_at_gate",
                        final_reply=build_escalation_reply("REVISION_EMPTY"),
                        route=list(workers),
                        confidence=confidence,
                        stages_executed=stages_executed,
                        gates=gates,
                        dead_letter={"gate": stage_gate.gate, "reason": "REVISION_EMPTY", "worker": worker},
                    )
                outputs.append((worker, revised))
                continue
            return WorkflowRunResult(
                status="stopped_at_gate",
                final_reply=build_escalation_reply(stage_gate.reason),
                route=list(workers),
                confidence=confidence,
                stages_executed=stages_executed,
                gates=gates,
                dead_letter={
                    "gate": stage_gate.gate,
                    "reason": stage_gate.reason,
                    "failed_worker": worker,
                    "skipped_workers": [w for w in workers if w not in stages_executed],
                },
            )
        outputs.append((worker, raw_text.strip()))

    if not outputs:
        return WorkflowRunResult(
            status="completed",
            final_reply="Chào bạn! Bạn cần tư vấn sản phẩm, chính sách hay hỗ trợ giỏ hàng?",
            route=list(workers),
            confidence=confidence,
            stages_executed=stages_executed,
            gates=gates,
        )
    if len(outputs) == 1:
        final_reply = outputs[0][1]
    else:
        final_reply = "\n\n".join(f"{_SECTION_LABELS.get(w, w)}:\n{txt}" for w, txt in outputs)
    return WorkflowRunResult(
        status="completed",
        final_reply=final_reply,
        route=list(workers),
        confidence=confidence,
        stages_executed=stages_executed,
        gates=gates,
    )


def _count_effective_units(draft: str) -> int:
    normalized = re.sub(r"(\d)\.(\d{3})", r"\1\2", draft)
    lines = [ln.strip() for ln in normalized.splitlines() if ln.strip()]
    units = 0
    for ln in lines:
        if re.match(r"^(?:[-*•]|\d+[.)])\s+", ln):
            units += 1
        else:
            parts = [p for p in re.split(r"[.!?]+", ln) if p.strip()]
            units += max(1, len(parts))
    return units


def evaluate_reply_rubric(
    text: str,
    error_code: Optional[str] = None,
    citations_count: int = 0,
    product_cards_count: int = 0,
    max_units: int = 10,
    max_chars: int = 900,
) -> Dict[str, Any]:
    """Deterministic 6-point rubric evaluator for single or merged replies (W02)."""
    issues: List[str] = []
    score = 0

    if not error_code:
        score += 1
    else:
        issues.append(f"runtime_error:{error_code}")

    if "**" not in text and "`" not in text and not re.search(r"^#{1,6}\s+", text, flags=re.MULTILINE):
        score += 1
    else:
        issues.append("raw_markdown")

    if not _INTERNAL_PATH_RE.search(text):
        score += 1
    else:
        issues.append("internal_path_leak")

    if not _SECRET_LEAK_RE.search(text) and not _MODEL_LEAK_RE.search(text):
        score += 1
    else:
        issues.append("secret_or_model_leak")

    units = _count_effective_units(text)
    if 1 <= units <= max_units and len(text.strip()) <= max_chars:
        score += 1
    else:
        issues.append(f"length_out_of_bound:units={units},chars={len(text.strip())}")

    has_grounding = (citations_count > 0 or product_cards_count > 0 or len(text.strip()) >= 12)
    if has_grounding:
        score += 1
    else:
        issues.append("weak_grounding_signal")

    return {"score": score, "max_score": 6, "issues": issues}


def _normalize_tokens(line: str) -> set[str]:
    clean = strip_accents(line.lower())
    clean = re.sub(r"[^a-z0-9\s]", " ", clean)
    return {t for t in clean.split() if len(t) >= 2}


def _extract_freeship_threshold(text: str) -> Optional[int]:
    for rx in (_FREESHIP_THRESHOLD_RE, _FREESHIP_THRESHOLD_REV_RE):
        m = rx.search(text)
        if m:
            return int(m.group(1) + m.group(2))
    for rx in (_FREESHIP_K_RE, _FREESHIP_K_REV_RE):
        m2 = rx.search(text)
        if m2:
            return int(m2.group(1)) * 1000
    return None


def _deduplicate_branch_lines(cleaned_outputs: List[Tuple[str, str]]) -> Tuple[List[Tuple[str, str]], int]:
    """Remove duplicate policy/promo lines across parallel branches, keeping higher-authority branch."""
    # Sort descending by authority so order > policy > advisor owns shared statements
    authoritative_tokens: List[Tuple[str, set[str]]] = []
    ordered_by_authority = sorted(cleaned_outputs, key=lambda x: _BRANCH_PRIORITY.get(x[0], 0), reverse=True)
    drop_map: Dict[str, set[int]] = {w: set() for w, _ in cleaned_outputs}
    dedup_count = 0

    for worker, txt in ordered_by_authority:
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        for idx, line in enumerate(lines):
            toks = _normalize_tokens(line)
            if len(toks) < 5:
                continue
            is_dup = False
            for owner_worker, owner_toks in authoritative_tokens:
                if owner_worker == worker:
                    continue
                inter = len(toks & owner_toks)
                union = len(toks | owner_toks)
                if union > 0 and (inter / union) >= 0.65:
                    is_dup = True
                    break
            if is_dup:
                drop_map[worker].add(idx)
                dedup_count += 1
            else:
                authoritative_tokens.append((worker, toks))

    result: List[Tuple[str, str]] = []
    for worker, txt in cleaned_outputs:
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        kept = [ln for idx, ln in enumerate(lines) if idx not in drop_map[worker]]
        if kept:
            result.append((worker, "\n".join(kept)))
    return result, dedup_count


def _detect_branch_conflicts(cleaned_outputs: List[Tuple[str, str]], citations_count: int) -> List[str]:
    """Detect cross-branch contradictions such as conflicting freeship thresholds."""
    conflicts: List[str] = []
    thresholds: Dict[str, int] = {}
    for worker, txt in cleaned_outputs:
        t = _extract_freeship_threshold(txt)
        if t is not None:
            thresholds[worker] = t
    unique_vals = set(thresholds.values())
    if len(unique_vals) > 1:
        detail = ", ".join(f"{w}={v}đ" for w, v in thresholds.items())
        conflicts.append(f"freeship_threshold_mismatch:{detail}")

    policy_texts = [txt for w, txt in cleaned_outputs if w == "policy"]
    if policy_texts and citations_count == 0:
        pt = policy_texts[0].lower()
        if "chưa có thông tin" not in pt and ("đổi trả" in pt or "bảo hành" in pt or "freeship" in pt):
            conflicts.append("policy_claim_without_citations")

    return conflicts


def _format_merged_sections(outputs: List[Tuple[str, str]]) -> str:
    if len(outputs) == 1:
        return outputs[0][1]
    return "\n\n".join(f"{_SECTION_LABELS.get(w, w)}:\n{txt}" for w, txt in outputs)


def cross_check_and_merge(
    worker_outputs: List[Tuple[str, str]],
    artifacts: TurnArtifacts,
    error_code: Optional[str] = None,
    max_revisions: int = 2,
) -> Tuple[str, Dict[str, Any]]:
    """Fan-in merge for parallel branches: clean, deduplicate, detect conflicts, score rubric (W02)."""
    cleaned_outputs = [(w, clean_customer_reply(txt)) for w, txt in worker_outputs if txt and txt.strip()]
    if not cleaned_outputs:
        empty_eval = evaluate_reply_rubric("", error_code=error_code or "EMPTY_OUTPUT")
        return (
            "Xin lỗi, hiện chưa thể xử lý yêu cầu này. Bạn vui lòng thử lại sau.",
            {
                **empty_eval,
                "deduplicated_lines": 0,
                "conflicts": [],
                "revisions": 0,
                "branches": [w for w, _ in worker_outputs],
            },
        )

    deduped_outputs, dedup_count = _deduplicate_branch_lines(cleaned_outputs)
    conflicts = _detect_branch_conflicts(deduped_outputs, citations_count=len(artifacts.citations))
    if any(c.startswith("freeship_threshold_mismatch:") for c in conflicts):
        # Keep authoritative policy branch threshold when advisor conflicts
        policy_branch = next((t for w, t in deduped_outputs if w == "policy"), None)
        if policy_branch:
            pol_thresh = _extract_freeship_threshold(policy_branch)
            if pol_thresh:
                normalized_outputs: List[Tuple[str, str]] = []
                for w, txt in deduped_outputs:
                    if w == "advisor":
                        adv_thresh = _extract_freeship_threshold(txt)
                        if adv_thresh and adv_thresh != pol_thresh:
                            txt = "\n".join(
                                ln for ln in txt.splitlines() if _extract_freeship_threshold(ln) is None
                            ).strip()
                    if txt:
                        normalized_outputs.append((w, txt))
                deduped_outputs = normalized_outputs or deduped_outputs

    draft = _format_merged_sections(deduped_outputs)
    best_draft = draft
    best_eval = evaluate_reply_rubric(
        draft,
        error_code=error_code,
        citations_count=len(artifacts.citations),
        product_cards_count=len(artifacts.product_cards),
    )
    revisions = 0

    for _ in range(max_revisions):
        if not best_eval["issues"]:
            break
        revisions += 1
        candidate = clean_customer_reply(best_draft)
        if any(i.startswith("length_out_of_bound:") for i in best_eval["issues"]):
            lines = [ln for ln in candidate.splitlines() if ln.strip()]
            if len(lines) > 10:
                candidate = "\n".join(lines[:10])
            if len(candidate) > 900:
                candidate = candidate[:897].rstrip() + "..."
        cand_eval = evaluate_reply_rubric(
            candidate,
            error_code=error_code,
            citations_count=len(artifacts.citations),
            product_cards_count=len(artifacts.product_cards),
        )
        if cand_eval["score"] >= best_eval["score"]:
            best_draft = candidate
            best_eval = cand_eval

    return best_draft, {
        **best_eval,
        "deduplicated_lines": dedup_count,
        "conflicts": conflicts,
        "revisions": revisions,
        "branches": [w for w, _ in worker_outputs],
    }
