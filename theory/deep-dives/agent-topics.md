# AI Agents — Deep-Dive Topics (`T01`–`T17`)

> Supplementary reference mapped to [Module 3 · Tool Calling & MCP](../modules/m3-tool-calling-mcp.md), [Module 4 · Agent](../modules/m4-agent.md), [Module 5 · Multi-agent](../modules/m5-multi-agent.md), [Module 6 · Orchestrator](../modules/m6-orchestrator.md), and [Module 8 · Harness](../modules/m8-harness.md).  
> *Note: source archive did not include text for `T04` (Designing tools), `T05` (Context engineering), and `T13` (Multi-agent); those topics are covered in `m3-tool-calling-mcp.md`, `m4-agent.md` (`A05`), and `m5-multi-agent.md` respectively.*

## Group I · Foundations

| Topic | Summary |
| --- | --- |
| **T01 · Autonomy dial** | Spectrum of LLM calls: Single call (`~1`) -> Prompt chain (`2–5`) -> Router (`2–3`) -> Agent loop (`3–50`) -> Multi-agent (`10–500`). Escalate only when evals show failure, path is unpredictable, or breadth is required. |
| **T02 · Agent loop** | `Observe -> Think -> Act -> Stop`; explicit termination conditions and stop reasons. |
| **T03 · Tool calling** | Typed `tool_use <-> tool_result` contract validated and executed by the host. |

## Group II · Reasoning & Memory

| Topic | Summary |
| --- | --- |
| **T06 · Planning** | Plan-and-execute workflows with explicit replanning when observations invalidate assumptions. |
| **T07 · Reflection** | Self-verify loop with capped rounds; outcome depends strongly on verifier strength (tests/rubrics beat self-critique). |
| **T08 · Memory** | The write path determines usefulness; distinguish **semantic** (facts), **episodic** (past events/runs), and **procedural** (skills/how-to) memory. |
| **T09 · Durable execution** | Checkpoints + idempotency keys allow safe crash recovery and resume without duplicating side effects. |

## Group III · Agent Patterns

| Topic | Summary |
| --- | --- |
| **T10 · Chaining & routing** | Gated sequential chains and typed routers — cheap, predictable, and easy to test. |
| **T11 · Orchestrator-workers** | Lead plans dynamic subtasks with bounded fan-out and synthesizes strictly from worker outputs. |
| **T12 · Evaluator-optimizer** | Score drafts against an explicit bar and keep the best-so-far candidate within capped rounds. |
| **T14 · A2A lifecycle** | Task state machine for agent-to-agent collaboration. Key distinction: **MCP** connects `tool -> agent`; **A2A** connects `agent <-> agent`. |

## Group IV · Applied Agents

| Topic | Summary |
| --- | --- |
| **T15 · Coding agents** | Sandboxed edit/test loop paired with human review before merging. |
| **T16 · Computer use** | `Screenshot -> Act -> Verify` UI automation loop. |
| **T17 · Research agents** | Lead agent coordinating subagents to produce a cited, evidence-backed report. |
