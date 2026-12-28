# 4 · Agent — Bounded Autonomous Execution

> **Expected outcome:** Bounded autonomous execution.  
> **Category:** Runtime pattern · **Source:** [roadmap-m4](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)  
> **Deep dive:** [agent-topics.md](../deep-dives/agent-topics.md)

## Flow

```mermaid
flowchart LR
    S["Task + tools + limits"] --> L{"Limits exceeded?"}
    L -->|"no"| C["A01 · Call model"]
    L -->|"yes"| E["Escalate / partial"]
    C --> SR{"Read stop_reason"}
    SR -->|"tool_use"| R["Validate -> approve -> run"]
    R --> A["Append tool_result"]
    A --> L
    SR -->|"end_turn"| CG{"Completion gate"}
    SR -->|"max_tokens / refusal"| E
    CG -->|"fails: feed back"| C
    CG -->|"ok"| D["Done (verified)"]
    D --> EV["A03 · Agent evaluation"]
```

*Controls wrapping the loop:* `A04 Runtime + tool belt` -> `A02 Planning + state` -> `A05 Context + memory` -> `A06 Guardrails + HITL` -> `A07 Subagents` -> `A08 Observability`.

## Core Concepts & Reference

### Agent Anatomy

| Component | Purpose | Required | Typical Controls |
| --- | --- | --- | --- |
| **Model** | Reasoning, tool selection | Yes | Pinned model ID; thinking budget |
| **System prompt** | Role, goals, rules, output contract | Yes | Versioned with evals |
| **Tools** (built-in, custom, MCP) | Act and fetch context | Yes | Schemas, validation, least privilege |
| **Loop controller** | Run tools, append results, enforce limits | Yes | Max turns, budgets, timeout, `stop_reason` handling |
| **Permissions + hooks** | `allow`/`ask`/`deny`, deterministic checks | Write actions | Policy files, `PreToolUse` / `Stop` hooks |
| **State + memory** | Plan, progress, durable facts | Long tasks | Files, stores, compaction |
| **Skills** | On-demand procedures | Optional | Trigger tests |
| **Subagents** | Isolated delegated work | Optional | Depth / fan-out caps |
| **Observability** | Traces, metrics, replay | Production | Trace IDs, dashboards |
| **Human-in-the-loop** | Approvals, escalation | Irreversible actions | Approval UI, timeouts |

### Stop-Reason Handling (Claude Messages API)

| `stop_reason` | Action |
| --- | --- |
| `tool_use` | Validate args -> execute (parallel if independent) -> append `tool_result` -> next turn |
| `end_turn` | Run completion gate (tests / rubric); if failing, feed back within `MAX_TURNS` |
| `max_tokens` | Truncated output — never treat as success or parse partial JSON; continue or raise limit |
| `pause_turn` | Long server-side tool turn paused — send response back to continue |
| `refusal` | Stop, log, escalate to human; do not auto-retry with rephrasing |
| `stop_sequence` | Custom stop hit — handle per design |

### Bounded Loop Defaults

*Starting defaults — tune with evaluation data for each system:*
- `MAX_TURNS=25; MAX_TOOL_RETRIES=2; REPEAT_LIMIT=3; BUDGET_TOKENS=...; DEADLINE=now()+15min`
- Transient API errors: exponential backoff + jitter, max 3.
- Tool calls: schema check, repeat counter by `hash(name, args)`, approval, retry with idempotency key.

## Checkpoints

### A01 · Agent loop

- **Concept:** Autonomous tool use
- **Definition:** An agent dynamically chooses next actions.
- **Apply when:** Open-ended troubleshooting.
- **How it works:** Observes state, calls tools, evaluates results, stops at success or safety limits.
- **Case study:** Debug CI failure.
- **Best practice:** Use bounded steps and clear termination.
- **Core knowledge:** Send messages + tools -> if `stop_reason == tool_use`, execute and append `tool_result` -> repeat until `end_turn` or a limit; handle `max_tokens`, `pause_turn`, `refusal` explicitly; gather context -> act -> verify.

### A02 · Planning and state

- **Concept:** Context management
- **Definition:** State preserves goals and observations across steps.
- **Apply when:** Long-running tasks.
- **How it works:** Compact plans and checkpoints support continuity and recovery.
- **Case study:** Multi-file refactor.
- **Best practice:** Keep state relevant and traceable.
- **Core knowledge:** Finite context budget; compaction / summarisation; clearing stale tool results; structured notes (progress file, TODO list); just-in-time retrieval via paths/IDs; git commits as checkpoints.

### A03 · Agent evaluation

- **Concept:** Outcome quality
- **Definition:** Task success and safety are evaluated separately.
- **Apply when:** Before deployment.
- **How it works:** Representative tasks test outcomes and failures; human gates intercept high-impact actions.
- **Case study:** Agent prepares but does not merge PR.
- **Best practice:** Measure outcomes, latency, and failures.
- **Core knowledge:** Task, trial, grader, transcript, outcome; grader types: code-based, model-based, human; capability vs regression evals; `pass@k` (succeeds ≥1 time in `k`) vs `pass^k` (succeeds every time in `k`); reading transcripts.

### A04 · Agent runtime and tool belt

- **Concept:** Components of an agent harness
- **Definition:** Agent = model + system prompt + tools + loop controller + permissions + state. A harness (e.g., Claude Agent SDK, Claude Code) supplies the loop, built-in tools, and controls.
- **Apply when:** Choosing between a raw tool-use loop and an agent framework.
- **How it works:** Typical built-ins: file read/write/edit, glob/grep, shell, web search/fetch, task list, subagent delegation, plus MCP tools. Controller runs independent tools in parallel, enforces limits, and applies permission modes (auto / approve / plan-only).
- **Case study:** CI-failure agent with read-only repo access, shell restricted to test runner, and Jira MCP tool for comments.
- **Best practice:** Smallest tool set needed; read-only by default; separate planning from execution for risky work.

### A05 · Context engineering and memory

- **Concept:** Managing the agent's working memory
- **Definition:** Curating the smallest high-signal token set per step: what to load, when, and what to drop.
- **Apply when:** Long-horizon tasks, large codebases, multi-hour runs.
- **How it works:** Just-in-time retrieval (paths/IDs first); compaction near limit; stale tool-result clearing; structured notes (`NOTES.md`, TODO, progress file); durable long-term memory; subagents return condensed summaries.
- **Case study:** Multi-day migration resumes at step 14 from `progress.md` + git commits without re-reading the codebase.
- **Best practice:** Measure context per turn; put durable decisions in files; restate goal after compaction; never rely on verbatim "remembering".

### A06 · Guardrails: hooks, permissions and human-in-the-loop

- **Concept:** Deterministic control around a probabilistic loop
- **Definition:** Code-enforced checks that run regardless of what the model decides.
- **Apply when:** Any agent that writes, deletes, deploys, spends money, or contacts people.
- **How it works:** Permission rules (`allow` / `ask` / `deny`) gate tools. Hooks run on `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `Stop`, `SubagentStop`, `PreCompact`, `SessionStart`. Conflict precedence: `deny` > `ask` > `allow`. Sandboxing limits filesystem and network reach.
- **Case study:** `PreToolUse` blocks `rm -rf` and `kubectl delete` outside QA; `Stop` hook blocks completion until tests pass.
- **Best practice:** Must-always rules live in hooks/permissions; prompts handle judgement; require human approval for irreversible/external side effects; verify hooks also apply to subagents.

### A07 · Subagents

- **Concept:** Delegated agents with isolated context
- **Definition:** A separately configured agent (own system prompt, tools, optionally own model) invoked for a bounded task; returns a summary, not its full transcript.
- **Apply when:** Context-heavy side tasks (search, log analysis, review), specialized roles, or independent parallel work.
- **How it works:** Main agent delegates with a brief -> subagent works in fresh context -> returns condensed result. In Claude Code, defined as Markdown with frontmatter (`name`, `description`, `tools`, `model`) in `.claude/agents/` or `~/.claude/agents/`.
- **Case study:** Log-investigator subagent reads 200 MB of Splunk exports and returns a 30-line root-cause summary.
- **Best practice:** Narrow description, minimal tools, explicit output format; shallow delegation depth; parallelize only independent subtasks.

### A08 · Agent observability and failure modes

- **Concept:** Seeing and classifying what went wrong
- **Definition:** Structured traces of every model call, tool call, decision, and limit hit, plus a failure taxonomy.
- **Apply when:** Debugging, evaluation, incident review, production monitoring.
- **How it works:** Trace ID per run; spans record prompt version, model ID, tool name/args, result size, latency, tokens, stop reason. Failure tags: loop/no-progress, hallucinated tool/arg, fabricated fact, wrong tool, premature completion, permission denial, budget exhaustion, injection attempt.
- **Case study:** 12% of runs hit max turns because the agent re-reads the same file — fixed by improving the tool response.
- **Best practice:** Read transcripts weekly; convert every failure class into an eval case; alert on loop and budget signals.

## Runtime & Design Notes

- **Explicit limit statuses:** Check `DEADLINE`, `BUDGET`, and `MAX_TURNS` in code every turn; return partial results with explicit statuses (`budget_exhausted`, `max_turns_reached`, `no_progress_loop`) — never silent failures.
- **Tool call guard:** Hash `name + args` and stop on >3 repeats (`no_progress_loop`); append truncated results to control context growth.
- **Verified completion:** Success is verified by tool/test evidence, not model assertion. "I could not verify" is an allowed outcome.

## Evaluation Gateway

- **Gate criteria:** `pass^k` at agreed level on capability tasks; regression suite green; zero unapproved irreversible actions; cost and latency within budget.
- **Infinite-loop guard:** Hard caps (max turns, token/cost budget, wall-clock timeout); no-progress detector (same tool + args ≥3 times, or unchanged state for `N` turns); oscillation detector (`A -> B -> A`).
- **Hallucination guard:** Completion gate verifies claims via tests or tool evidence; cite file paths/outputs/sources; count hallucinated tools/args in traces; allow "I could not verify".
- **Max-retries policy:** Separate layers — API-level (transient, max 3, backoff + jitter), tool-level (max 2, idempotent only), task-level (max 1 with changed plan). Never stack retries across layers.
- **Architect key point:** Start with the simplest loop; add autonomy only where it measurably helps. Control flow, limits, and safety live in the harness; the model only proposes.

## Outcome Checklist

- [ ] Bounded agent loop handling every stop reason (`A01`).
- [ ] Persistent plan and progress resumable from a fresh context (`A02`, `A05`).
- [ ] Multi-trial eval (`pass@k` / `pass^k`) with deterministic graders (`A03`).
- [ ] Least-privilege tool belt and permission mode (`A04`).
- [ ] Hooks / permissions and completion gate enforcing must-always rules (`A06`).
- [ ] Subagent isolating a context-heavy subtask with verified output (`A07`).
- [ ] Structured traces and failure taxonomy from real runs (`A08`).
