# Theory — L2c → L3a AI Systems Knowledge Base

Single-source-of-truth study notes covering the 9 roadmap modules, cross-cutting standards, and deep-dive handbooks. All duplicated node indices and raw scraper boilerplate have been removed.

## Start Here

- [00-overview-and-standards.md](00-overview-and-standards.md) — learning goal, `G1–G9` AI code assistant map, 3-layer architecture (`X3`), pattern chooser (`X2`), evaluation gateway standard (`X1`), and architect principles.

## Reading Order (9 Modules)

| # | Module | Checkpoints | Category | Deep Dive |
| --- | --- | --- | --- | --- |
| 1 | [modules/m1-prompting.md](modules/m1-prompting.md) | `P01–P03` | Building block | [prompting-handbook.md](deep-dives/prompting-handbook.md) |
| 2 | [modules/m2-skill.md](modules/m2-skill.md) | `S01, S03–S07` (+ `S02`) | Building block | — |
| 3 | [modules/m3-tool-calling-mcp.md](modules/m3-tool-calling-mcp.md) | `T01–T03` | Building block | [agent-topics.md](deep-dives/agent-topics.md) |
| 4 | [modules/m9-rag.md](modules/m9-rag.md) | `R01–R02` | Building block | [rag-topics.md](deep-dives/rag-topics.md) |
| 5 | [modules/m4-agent.md](modules/m4-agent.md) | `A01–A08` | Runtime pattern | [agent-topics.md](deep-dives/agent-topics.md) |
| 6 | [modules/m5-multi-agent.md](modules/m5-multi-agent.md) | `M01–M03` | Runtime pattern | [agent-topics.md](deep-dives/agent-topics.md) |
| 7 | [modules/m6-orchestrator.md](modules/m6-orchestrator.md) | `O01–O03` | Runtime pattern | [agent-topics.md](deep-dives/agent-topics.md) |
| 8 | [modules/m7-workflow.md](modules/m7-workflow.md) | `W01–W03` (+ `W04`) | Runtime pattern | — |
| 9 | [modules/m8-harness.md](modules/m8-harness.md) | `H01–H02` | Infrastructure | [agent-topics.md](deep-dives/agent-topics.md) |

## Three Categories

- **Building blocks:** Prompting (`M1`), Skill (`M2`), Tool Calling & MCP (`M3`), RAG (`M9`) — instructions, procedures, capabilities, and evidence.
- **Runtime patterns:** Agent (`M4`), Multi-agent (`M5`), Orchestrator (`M6`), Workflow (`M7`) — loops, delegation, coordination, and fixed stages.
- **Infrastructure:** Harness (`M8`) — the runtime around every pattern; no agent, orchestrator, or workflow runs without one.

## Deep-Dive Handbooks

- [deep-dives/prompting-handbook.md](deep-dives/prompting-handbook.md) — fundamentals, `PE-01..PE-18`, output control (`SALT`, `5 Elements`), reasoning techniques, `LARF` evaluation, limitations, and task applications.
- [deep-dives/agent-topics.md](deep-dives/agent-topics.md) — 18 agent topics (`T01–T17`): autonomy dial, loop, planning, reflection, memory, durable execution, patterns, `MCP` vs `A2A`, applied agents.
- [deep-dives/rag-topics.md](deep-dives/rag-topics.md) — 18 RAG topics (`RAG-01..RAG-18`): ingestion, chunking, embeddings, vector indexes/DBs, hybrid search, reranking, pre-filtering, contextual/GraphRAG/Agentic RAG.

## Progress Checklist

- [ ] **M1 · Prompting:** 6-part prompt (instructions, context, examples, output contract, reasoning, eval) + injection matrix.
- [ ] **M2 · Skill:** `SKILL.md` with spec-valid frontmatter, bounded loop, trigger precision/recall eval.
- [ ] **M3 · Tool / MCP:** schema-validated tools, `allow`/`ask`/`deny` permissions, `is_error` handling, no secret in traces.
- [ ] **M9 · RAG:** clean ingestion, header/structure chunking, hybrid + rerank, ACL pre-filter, citations + abstain.
- [ ] **M4 · Agent:** bounded loop, explicit `stop_reason` handling, completion gate, `pass@k` / `pass^k` eval.
- [ ] **M5 · Multi-agent:** isolated parallel sessions only when separable, delegation briefs, reconciled shared tests.
- [ ] **M6 · Orchestrator:** budgets, single retry owner, rubric evaluator, graceful partial failure.
- [ ] **M7 · Workflow:** gated stages, confidence-threshold router, kill switch, rollback, monitoring, cost report.
- [ ] **M8 · Harness:** loop controller, tool executor, context/skill loader, permissions/hooks, limits, replayable tracer.
- [ ] **X1 · Gateway:** classify every error before retry (transient -> backoff, invalid -> re-prompt, permanent -> escalate).
