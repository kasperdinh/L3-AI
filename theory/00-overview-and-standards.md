# Overview & Cross-Cutting Standards (L2c → L3a)

> Source: [roadmap-overview](https://aim-training-tan.vercel.app/roadmap/library/roadmap-overview), internal `G1–G9` goal checklist, and `X1–X3` standards (`L2c → L3a Technical Skills Roadmap v1.1`).

## 1. Learning Goal & Focus

**Goal:** Master using and customizing AI coding assistants (Copilot / Codex / Claude Code) against checklist `G1–G9` (`G9` is an extension).

- **~70% effort:** agent kit (skills, MCP, agents, workflows, evals).
- **~30% effort:** small sample project used strictly to test and demonstrate the agent kit (avoid heavy business logic that distracts from `G1–G9`).
- **Deliverables:** explain `G1–G9` with notes, produce concrete proof artifacts for each item, and apply them to a working sample project.
- **Target (`L3a` specialist):** a deployed GenAI solution addressing a real user need (`W03`), with tests, owner, kill switch, rollback, and a demonstration.

### Mapping `G1–G9` to AI Coding Assistants

| Checklist | Relevance | Examples in Copilot / Codex / Claude Code | Proof Artifact |
| --- | --- | --- | --- |
| **G1 · Prompting** | Very high | Clear prompts, `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md` | `AGENTS.md` / `CLAUDE.md` + before/after output |
| **G2 · Skill** | High | Claude Code Skills, slash commands, Copilot prompt files | 2–3 custom skills or slash commands |
| **G3 · Tool Calling, MCP** | Very high | File read/edit, shell, MCP servers (GitHub, DB, browser) | 1 custom MCP server working in a client |
| **G4 · Agent** | Very high | Agent mode (plan -> edit -> test) | Agent handling issue -> fix -> test -> PR + trace |
| **G5 · Multi-agent** | High | Subagents, parallel tasks on Codex cloud | Subagents split across test/review/doc |
| **G6 · Orchestrator** | Medium | Main agent delegating to subagents; coding agent on issues | Shared with `G5` |
| **G7 · Workflow** | High | Hooks, GitHub Actions, issue -> PR -> review | Action running PR review/fix + quality hooks |
| **G8 · Harness** | Very high | Claude Code / Codex CLI runtime (context, permissions, sandbox, hooks) | Eval suite: 10–20 tasks measuring pass rate, tokens, latency |
| **G9 · RAG** | Low–medium | Codebase indexing (often grep/file search over classic vector RAG) | RAG over internal docs with citations + abstain |

## 2. Roadmap Map (L2c → L3a)

```mermaid
flowchart LR
    B["L2c Baseline (3)"] --> M1["1 · Prompting (P01-P03)"]
    M1 --> M2["2 · Skill (S01, S03-S07)"]
    M2 --> M3["3 · Tool / MCP (T01-T03)"]
    M3 --> M4["4 · Agent (A01-A08)"]
    M4 --> M5["5 · Multi-agent (M01-M03)"]
    M5 --> M6["6 · Orchestrator (O01-O03)"]
    M6 --> M7["7 · Workflow (W01-W03)"]
    M7 --> M8["8 · Harness (H01-H02)"]
    M8 --> M9["9 · RAG (R01-R02)"]
    M9 --> L3["L3a Specialist"]
```

> Modules are grouped into 3 categories — **not** always run as a sequential 9-step pipeline in a real app.

| # | Module | Checkpoints | Expected Outcome | Exit Gate |
| --- | --- | --- | --- | --- |
| 0 | **L2c Baseline** | 3 checkpoints | Starting point (GIF.NTG AI Assessment Framework) | Entry to `M1` |
| 1 | [Prompting](modules/m1-prompting.md) | `P01–P03` | Reliable, robust model instructions | ≥90% schema-valid outputs; measurable gain on holdout set |
| 2 | [Skill](modules/m2-skill.md) | `S01, S03–S07` (+ `S02`) | Reusable agent capabilities | Trigger precision/recall meet threshold on ≥20 labelled prompts; beats baseline; peer review signed off |
| 3 | [Tool Calling, MCP](modules/m3-tool-calling-mcp.md) | `T01–T03` | Secure external tool integration | Tool-selection accuracy & arg validity meet threshold; denied-call test passes; no credential in traces |
| 4 | [Agent](modules/m4-agent.md) | `A01–A08` | Bounded autonomous execution | `pass^k` at agreed level; regression green; zero unapproved irreversible actions; within budget |
| 5 | [Multi-agent](modules/m5-multi-agent.md) | `M01–M03` | Concurrent agents, isolated scopes | Shared tests pass; quality gain justifies token & review cost |
| 6 | [Orchestrator](modules/m6-orchestrator.md) | `O01–O03` | Controlled coordination & synthesis | Beats simpler alternative within budget; failure injection triggers fallback/escalation |
| 7 | [Workflow](modules/m7-workflow.md) | `W01–W03` (+ `W04`) | Production-oriented GenAI workflows | Readiness review passed: evals, SLOs, monitoring, runbook, kill switch, pinned models, security |
| 8 | [Harness](modules/m8-harness.md) | `H01–H02` | Runtime turning a model into a skill/agent | Controls loop, tools, context, skills, permissions, limits, state, tracing in code |
| 9 | [RAG](modules/m9-rag.md) | `R01–R02` | Grounded, permission-aware retrieval | Retrieval & generation metrics evaluated separately; cites chunks; abstains when missing |

## 3. Cross-Cutting Standards

### X1 · Evaluation Gateway Standard (Error & Retry Policy)

Every module gateway enforces the same reliability controls **in code, with evidence**: infinite-loop guards, hallucination guards, retries, budget/latency caps, safety for irreversible actions, and observability.

| Error Class | Action |
| --- | --- |
| **Transient** (`429`, `529`, `5xx`, timeout) | Exponential backoff + jitter, honour `retry-after`, max 3 -> fallback or escalate |
| **Invalid output** (schema mismatch / bad JSON) | Re-prompt 1–2 times with exact validation error -> fail visibly |
| **Tool business error** (not found / conflict) | Return `is_error` with reason; let agent re-plan within turn limit |
| **Permanent / unsafe** (`400`, `401`/`403`, `refusal`, non-idempotent side effect) | **Never retry** — stop, log, escalate to human; side effects require idempotency keys |

### X2 · Pattern Chooser (Start Simple, Escalate on Evidence)

```text
One prompt enough?       -> Prompting (single call)
Tools + path known?      -> Workflow (chain, route)
Tools + path unknown?    -> Agent (single bounded loop)
Parallel subtasks?       -> Multi-agent (isolated worktrees)
Plan + delegate + merge? -> Orchestrator (coordinator + workers)
Private / changing data? -> RAG as a tool (or pipeline) inside any pattern
```

**Escalation rules:**
- Reusable procedure -> add a `Skill`.
- Needs stage gates or parallel branches -> use `Workflow` stages.
- Context overflow or independent tasks -> `Multi-agent`.
- Workers need dynamic coordination -> `Orchestrator` (always cap depth, fan-out, and budget).
- Agent must refine queries -> `Agentic RAG`.

### X3 · End-to-End Architecture (3 Layers)

| Layer | Components | Role |
| --- | --- | --- |
| **Building blocks** | Prompting, Skill, Tool Calling/MCP, RAG | What the model works with (instructions, procedures, capabilities, evidence) |
| **Runtime patterns** | Agent, Multi-agent, Orchestrator, Workflow | How work gets executed (loops, delegation, coordination, stages) |
| **Infrastructure** | Harness (loop controller, tool executor, context + skill loader, permissions + hooks + limits, state + tracer) | Runs every pattern with deterministic guardrails and replayable traces |

## 4. Architect Principles

1. **Simplicity first** — pick the simplest pattern that passes evals; escalate only on measured evidence.
2. **Determinism around probability** — put control flow, limits, and security rules in code/hooks/permissions, not prose.
3. **Evaluation-driven development** — version prompts/skills/models and compare against a baseline on a fixed holdout set.
4. **Fail closed and visibly** — no open-ended self-correction, no silent truncation, explicit error/partial statuses.
5. **Defence in depth** — separate instructions from untrusted data, least privilege, human approval for irreversible actions.
6. **Measure the trade-off** — track quality, cost, latency, and risk together.

## 5. Recommended Study Sequence

1. Foundations: [prompting-handbook.md](deep-dives/prompting-handbook.md) (`PE-01..PE-06`) + [rag-topics.md](deep-dives/rag-topics.md) (`RAG-01..RAG-05`) + `M1 → M2 → M3`.
2. Core agentics: `M4` + [agent-topics.md](deep-dives/agent-topics.md) (`T01–T03`, `T06–T09`).
3. Coordination: [agent-topics.md](deep-dives/agent-topics.md) (`T10–T14`) + `M5 → M6`.
4. Production & depth: `M7 → M8` + [rag-topics.md](deep-dives/rag-topics.md) (`RAG-09..RAG-18`) + [agent-topics.md](deep-dives/agent-topics.md) (`T15–T17`).
