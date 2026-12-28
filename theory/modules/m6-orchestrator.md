# 6 · Orchestrator — Controlled Coordination & Synthesis

> **Expected outcome:** Controlled coordination and synthesis.  
> **Category:** Runtime pattern · **Source:** [roadmap-m6](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m6)  
> **Deep dive:** [agent-topics.md](../deep-dives/agent-topics.md) (T11 Orchestrator-workers, T12 Evaluator-optimizer, T14 A2A)

## Flow

```mermaid
flowchart LR
    REQ["Variable complex request"] --> O01["O01 · Plan, route, delegate"]
    O01 --> WA["Worker A"]
    O01 --> WB["Worker B"]
    O02["O02 · Retries + budgets"] -->|"limits"| WB
    O02 -->|"budget out"| P["Best partial + status"]
    WA --> AGG["Aggregate + synthesise"]
    WB --> AGG
    AGG --> O03["O03 · Evaluator"]
    O03 -->|"threshold met"| G["Evaluation gateway"]
    O03 -->|"revise: max 3 rounds"| O01
```

## Checkpoints

### O01 · Routing and worker orchestration

- **Concept:** Coordination patterns
- **Definition:** Routing follows known paths; orchestrators delegate dynamic subtasks.
- **Apply when:** Complex variable tasks.
- **How it works:** Coordinator chooses workers, distributes work, and synthesizes results.
- **Case study:** Incident triage across subsystems.
- **Best practice:** Start with simple routing.
- **Core knowledge:** Anthropic pattern taxonomy (*Building Effective Agents*): prompt chaining, routing, parallelization (sectioning / voting), orchestrator-workers, evaluator-optimizer, autonomous agent. Orchestrator-workers: lead plans, delegates to workers with isolated contexts, then synthesizes.

### O02 · Retries and budgets

- **Concept:** Operational bounds
- **Definition:** Work must stop or recover safely.
- **Apply when:** Unreliable tools or costly runs.
- **How it works:** Timeout, retry, and concurrency limits trigger fallbacks or escalation.
- **Case study:** Timed-out scanning worker.
- **Best practice:** Use bounded idempotent retries.
- **Core knowledge:** Transient (`429`, `529`, `5xx`, timeout) vs permanent (`400`, `401`/`403`, `404`); exponential backoff with jitter; honour `retry-after`; idempotency keys; circuit breaker (`closed` / `open` / `half-open`); budget dimensions: tokens, cost, time, steps, fan-out.

### O03 · Evaluator and aggregation

- **Concept:** Output synthesis
- **Definition:** Worker results are combined and checked.
- **Apply when:** Multi-perspective review.
- **How it works:** Aggregator combines results; evaluator feedback triggers limited revisions.
- **Case study:** Consolidated release recommendation.
- **Best practice:** Ground quality checks in tests.
- **Core knowledge:** Evaluator-optimizer loop; weighted rubric; acceptance threshold; independent evaluator (different prompt, context, or model); keep the best-so-far candidate.

## Runtime & Design Notes

- **When to escalate:** Use an orchestrator only when subtasks are variable. Known categories -> simple routing; fixed pipeline -> workflow. Encode effort scaling (simple request -> 1 worker; complex -> several with a hard cap).
- **Grounded synthesis:** Synthesis uses only claims present in worker outputs (traceable to worker + evidence); label low-confidence findings instead of upgrading them.
- **Worker isolation & budget exhaustion:** Workers run with isolated context, brief, turn/time caps, and cannot re-delegate back to parent. When budget runs out, return best partial result with an explicit status; circuit breaker opens on repeated failures; retry budget ≈10–20% extra calls per run.

## Evaluation Gateway

- **Gate criteria:** Orchestrated system beats the simpler alternative on the eval set within budget; failure-injection test shows correct fallback / escalation.
- **Infinite-loop guard:** Global shared budget; evaluator-optimizer capped (e.g., max 3 rounds) and stops on no improvement; orchestrator cannot spawn itself; circuit breaker opens on repeated worker failure.
- **Hallucination guard:** Synthesis strictly traces claims to worker outputs; independent evaluator checks factual consistency; low-confidence results remain labelled.
- **Max-retries policy:** One retry owner per call path; retry budget per run (≤10–20% extra calls); non-idempotent actions require idempotency keys or are never retried; exhausted budget returns best-so-far with status.
- **Architect key point:** An orchestrator is a distributed system — design for partial failure, back-pressure, and observability first, cleverness second.

## Outcome Checklist

- [ ] Written justification for routing vs orchestrator-workers (`O01`).
- [ ] Time, step, token, cost, and concurrency budgets with fallbacks (`O02`).
- [ ] Rubric-based evaluator with bounded revision loop (`O03`).
- [ ] Demonstrated graceful degradation when a worker fails.
