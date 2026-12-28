# 5 · Multi-agent — Concurrent Agents, Isolated Responsibilities

> **Expected outcome:** Concurrent agents with isolated responsibilities.  
> **Category:** Runtime pattern · **Source:** [roadmap-m5](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m5)  
> **Deep dive:** [agent-topics.md](../deep-dives/agent-topics.md)

## Flow

```mermaid
flowchart LR
    SP["Split independent tasks"] --> M02["M02 · Delegation brief"]
    M02 --> A["M01 · Session A (worktree)"]
    M02 --> B["Session B (worktree)"]
    M02 --> C["Session C (worktree)"]
    A --> M03["M03 · Reconcile results"]
    B --> M03
    C --> M03
    M03 --> T{"Shared tests pass?"}
    T -->|"pass"| G["Evaluation gateway"]
    T -->|"fail: refine brief once"| M02
```

## Checkpoints

### M01 · Agent multiplexing

- **Concept:** Parallel agent sessions
- **Definition:** Several independent agents work concurrently.
- **Apply when:** Separable sprint tasks.
- **How it works:** 2–4 sessions work in isolated contexts while progress is coordinated.
- **Case study:** Tests, docs, and API review in parallel.
- **Best practice:** Avoid overlapping edits.
- **Core knowledge:** Separate context windows per session; git worktrees or branches per session; human as coordinator; agreed merge cadence and definition of done.

### M02 · Delegation contracts

- **Concept:** Worker task decomposition
- **Definition:** Each worker has bounded scope and output expectations.
- **Apply when:** Parallel research and coding.
- **How it works:** Parent assigns tasks; workers return outputs checked against contracts.
- **Case study:** Separate security and performance reviews.
- **Best practice:** Define acceptance and provenance.
- **Core knowledge:** Delegation brief = objective, scope & out-of-scope, inputs, allowed tools, output format, effort budget, stop condition; workers return a condensed result with evidence, not their full transcript.

### M03 · Result reconciliation

- **Concept:** Conflict management
- **Definition:** Parallel outputs may disagree or collide.
- **Apply when:** Shared repository work.
- **How it works:** An integrator compares changes, resolves conflicts, and runs common validation.
- **Case study:** Two incompatible API proposals.
- **Best practice:** Assign one integration owner.
- **Core knowledge:** Conflict types: textual merge, semantic (both build, behavior conflicts), factual disagreement; resolve via tests, evidence quality, or a named human decision.

## Runtime & Design Notes

- **Parallelize only separable work:** Do not parallelize tightly coupled tasks. Size human review capacity first — parallel sessions multiply review load.
- **No overlapping files:** Give each of the 2–4 sessions its own context window and git worktree/branch.
- **Evidence-based reconciliation:** Re-run shared tests after merging. Resolve factual conflicts by evidence and source quality (not worker confidence), and log every reconciliation decision with its reason.

## Evaluation Gateway

- **Gate criteria:** Integrated result passes shared tests; quality gain over single-agent baseline justifies measured token and review cost.
- **Infinite-loop guard:** Fan-out cap and delegation depth cap (e.g., depth 1–2) enforced in code; workers cannot re-delegate back to parent; per-worker turn and time limits.
- **Hallucination guard:** Workers return evidence with findings; integrator rejects claims without evidence; surface contradictions instead of merging them away.
- **Max-retries policy:** Retry a failed worker at most once with a refined brief, then reassign or escalate; prevent duplicate side effects via idempotency keys and branch isolation.
- **Architect key point:** Parallelism multiplies cost and review load. Use it only for independent work, and keep one accountable integration owner.

## Outcome Checklist

- [ ] Runs 2–4 isolated parallel sessions without file collisions (`M01`).
- [ ] Writes delegation briefs with scope, tools, output contract, and budget (`M02`).
- [ ] Reconciles conflicting outputs with evidence and logs decisions (`M03`).
- [ ] Measures quality gain and extra token cost vs single-agent baseline.
