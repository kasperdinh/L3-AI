# 8 · Harness — The Runtime Turning a Model into a Skill or Agent

> **Expected outcome:** Understand, configure, and test the runtime that turns a model into a working skill or agent.  
> **Category:** Infrastructure · **Source:** [roadmap-m8](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m8)

## Flow

```mermaid
flowchart LR
    subgraph H01["H01 · Harness run loop"]
        CM["Context manager builds request"] --> MP["Model proposes"]
        MP --> PH["Permissions + hooks"]
        PH -->|"allowed"| TE["Tool registry + executor"]
        TE --> TR["Tracer logs step"]
        TR --> LM{"Limits reached?"}
        LM -->|"no"| CM
    end
    subgraph H02["H02 · Skill comes alive"]
        SC["Startup: scan skill folders"] --> MM["Model matches task"]
        MM --> LD["Harness loads SKILL.md"]
        LD --> US["Reads files / runs scripts"]
    end
    SC -->|"metadata in context"| CM
    US -->|"uses harness tools"| TE
```

## Core Concepts & Reference

### Harness Basics

- A harness is the code around the model that turns a single model call into a working skill or agent.
- **Division of labor:** the model decides *what* to do next; the harness decides *how* it runs (sends prompt, offers tools, executes tool calls, feeds results back, loads skills/memory, checks permissions, enforces limits, records traces).
- **Analogy:** like a test harness (driver + stubs + runner + reporter) around a system under test — the model is the brain, the harness is the body and safety rails.
- **Build vs buy:** ready-made (Claude Code, Claude Agent SDK) vs home-made (minimal Python loop around the Messages API).
- **Agent harness vs evaluation harness:** agent harness runs real work; eval harness runs it repeatedly against a test set and scores results.

### The 8 Parts of an Agent Harness

| Part | Responsibility |
| --- | --- |
| **Loop controller** | Calls the model, reads `stop_reason`, decides whether to continue |
| **Tool registry + executor** | Lists tools, validates arguments, executes them, returns real results |
| **Context manager** | Builds each request; trims or compacts when full |
| **Skill loader** | Exposes skill names + descriptions; loads `SKILL.md` and resources on demand |
| **Permissions + hooks** | `allow` / `ask` / `deny` each action; runs deterministic pre/post-tool checks |
| **Limits** | Max turns, wall-clock time, tokens, cost, repeated-call detection |
| **State + memory** | Persists plan, progress, and durable facts outside the conversation |
| **Tracer** | Logs every model call, tool call, decision, and limit hit for replay |

## Checkpoints

### H01 · Agent harness basics

- **Concept:** The runtime around the model
- **Definition:** Program that calls the model in a loop, runs requested tools, and controls context, permissions, limits, and logging.
- **Apply when:** Anytime a model must do more than answer one prompt (use tools, follow a skill, multi-step work).
- **How it works:** Send request -> model returns text or tool calls -> validate & execute tools -> append real results -> repeat until done or limit hit.
- **Case study:** Claude Code for coding; custom Python loop with Jira and Splunk tools for bug triage.
- **Best practice:** Start with a ready-made harness before writing your own; build custom only for control it cannot provide.
- **Core knowledge:** Model only proposes actions; harness executes them. Stop reasons (`tool_use`, `end_turn`, `max_tokens`, `refusal`) drive the loop. Limits and permissions live in harness code, not prompts.

### H02 · Running skills inside a harness

- **Concept:** How a skill comes alive
- **Definition:** A skill is passive files; the harness discovers it, shows its description, loads it on demand, and supplies the tools its instructions need.
- **Apply when:** Packaging team procedures (triage, test design, reporting) for any agent in the harness.
- **How it works:** Startup scan adds name + description -> model matches task -> harness loads `SKILL.md` -> model reads extra files or runs scripts via host tools.
- **Case study:** Test-case-design skill works in Claude Code (file read + shell); without a shell tool, its scripts cannot run.
- **Best practice:** Verify the harness provides every tool a skill requires; keep skill permissions no wider than harness policy.
- **Core knowledge:** Three loading levels (metadata always, `SKILL.md` on activation, files on demand). A skill cannot exceed its harness's tools and permissions.

## Runtime & Design Notes

- **First safety boundary:** If an action is not in the tool registry, the agent cannot execute it.
- **Avoid startup bloat:** Scan skill metadata only at startup — loading all skill bodies upfront is an anti-pattern.
- **Debugging misfired skills:** Check the harness trace first: was the skill discovered -> chosen -> loaded?
- **Replayability:** Log one trace ID per run alongside external state (`progress.md`) so every run can be audited and resumed.

## Outcome Checklist

- [ ] Explains `H01` (runtime around the model) and `H02` (how a skill comes alive in a harness).
- [ ] Defines a harness and traces how it discovers, loads, and executes a skill.
- [ ] Identifies when a harness is required and when to package a procedure as a skill.
- [ ] Walks through `H01` and `H02` case studies showing what the harness controls in each.
