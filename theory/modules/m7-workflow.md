# 7 · Workflow — Production-Oriented GenAI Workflows

> **Expected outcome:** Production-oriented GenAI workflows.  
> **Category:** Runtime pattern · **Source:** [roadmap-m7](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m7)  
> *Note: the module checklist also lists `W04` (operate on the approved stack with secrets, tracing, and cost reporting).*

## Flow

```mermaid
flowchart LR
    IN["Input"] --> W01["W01 · Stage + gate check"]
    W01 -->|"invalid: fail fast"| ESC["Escalate / safe default"]
    W01 --> RT{"Router"}
    RT -->|"unknown / low confidence"| ESC
    RT -->|"known category"| W02["W02 · Fan-out"]
    W02 --> FI["Fan-in + evaluator"]
    FI -->|"readiness review"| W03["W03 · Shipped GenAI solution"]
```

## Checkpoints

### W01 · Prompt chaining and routing

- **Concept:** Predetermined execution
- **Definition:** A workflow follows explicit stages.
- **Apply when:** Repeatable business processes.
- **How it works:** Validated outputs flow between predefined stages; conditions route errors.
- **Case study:** Ticket classification to tests.
- **Best practice:** Fail fast on invalid intermediate output.
- **Core knowledge:** Programmatic gate checks between steps; routing classifier with confidence threshold and fallback route; prompt caching for repeated prefixes.

### W02 · Parallel and evaluator workflows

- **Concept:** Compositional patterns
- **Definition:** Independent branches and feedback improve coverage.
- **Apply when:** Parallel analysis and refinement.
- **How it works:** Branches run independently then combine; evaluator checks outputs against a rubric.
- **Case study:** Parallel test and security review.
- **Best practice:** Track cost and cap iterations.
- **Core knowledge:** Sectioning (different subtasks in parallel) vs voting (same task sampled multiple times); fan-in strategies: merge, rank, vote, judge.

### W03 · Shipped GenAI solution

- **Concept:** End-to-end delivery
- **Definition:** A deployed solution addresses a real user need.
- **Apply when:** `L3a` specialist demonstration.
- **How it works:** Input, model, tools, validation, deployment, and monitoring form one usable system.
- **Case study:** Release-notes assistant.
- **Best practice:** Document ownership and operational controls.
- **Core knowledge:** NFRs (latency, cost per task, availability, data residency); observability (prompts, tool calls, tokens, outcomes); rollback; model version pinning; user feedback loop.

## Runtime & Design Notes

- **Predictable processes:** Prefer workflows over agents when code paths are known; every stage enforces an input/output contract.
- **Safe routing:** Every router requires an `unknown / escalate` branch; low-confidence classifications route to a human or safe default, never a guess.
- **Fan-in reconciliation & branch timeouts:** Reconcile outputs (merge, rank, vote, judge) rather than concatenating blindly. Give every branch its own timeout so one slow branch cannot block fan-in.

## Evaluation Gateway

- **Gate criteria:** Production readiness review passed: eval suite, SLOs (latency, cost per task), monitoring, runbook, kill switch, pinned model versions, security review.
- **Infinite-loop guard:** Graph is acyclic or every cycle has an explicit counter; end-to-end timeout per run; dead-letter queue (DLQ) for items exceeding limits.
- **Hallucination guard:** Every stage validates input and output; grounded stages require citations; sample outputs for human review; drift alerts on quality metrics.
- **Max-retries policy:** Per-stage retry (transient only, max 3, backoff + jitter); poison messages go to DLQ after limit; whole-run replays are manual and idempotent.
- **Architect key point:** Prefer predictable workflows over agents where the path is known; reliability, cost, and operability are product features.

## Outcome Checklist

- [ ] Chained / routed workflow with gate checks and an escalate route (`W01`).
- [ ] Parallel or evaluator workflow with measured quality vs cost (`W02`).
- [ ] Shipped end-to-end solution with tests, owner, kill switch, and rollback (`W03`).
- [ ] Operated on approved stack with secrets, tracing, and cost reporting (`W04`).
