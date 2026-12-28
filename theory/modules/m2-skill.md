# 2 · Skill — Reusable Agent Capabilities

> **Expected outcome:** Reusable agent capabilities.  
> **Category:** Building block · **Source:** [roadmap-m2](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)  
> *Note: the module checklist also lists `S02` (three-tier loading trace); its detailed checkpoint text is covered under Core Concepts below.*

## Flow

```mermaid
flowchart LR
    S01["S01 · Skill anatomy"] --> S06["S06 · Instructions"]
    S06 --> S04["S04 · Triggers"]
    S04 -->|"activates"| S05["S05 · Runtime"]
    S05 -->|"loads in tiers"| L["Three-tier loading"]
    S05 --> S03["S03 · Testing + safety"]
    S03 -->|"trigger tests fail: narrow scope"| S04
    S03 --> S07["S07 · Distribution"]
    S07 -->|"release"| G["Evaluation gateway"]
```

## Core Concepts & Reference

### Three-Tier Loading (`S02`)

1. **Level 1 (always in context):** `name` and `description` only.
2. **Level 2 (on activation):** `SKILL.md` body is loaded when matched.
3. **Level 3 (on demand):** `references/`, `scripts/`, and `assets/` are read or executed as needed; only script stdout/stderr enters context, not script source.

### Folder Anatomy

- `api-contract-testing/` — folder name equals the `name` field.
- `SKILL.md` — **required**: YAML frontmatter + instructions.
- `scripts/` — optional executable helpers (only output enters context).
- `references/` — optional docs loaded on demand, one level deep.
- `assets/` — optional templates, fixtures, static files.

### Frontmatter Rules

| Field | Required | Rules |
| --- | --- | --- |
| `name` | Yes | 1–64 chars; lowercase `a–z`, `0–9`, hyphens; no leading/trailing/consecutive hyphens; must match folder name |
| `description` | Yes | 1–1,024 chars; third person; states what + when + trigger keywords (+ "not for …" if a sibling skill is close) |
| `license`, `compatibility`, `metadata` | No | Optional (`owner`, semantic `version`, changelog metadata) |
| `allowed-tools` | No | Experimental; space-separated pre-approved tools (client-dependent) |

### SKILL.md Default Template

- **Frontmatter:** `name`, `description`, `license`, `compatibility`, `metadata` (`owner`, `version`), `allowed-tools`.
- **Workflow checklist:** locate input (ask if missing; never invent endpoints) -> run validator script -> fix and re-run (max 3 rounds, then report) -> fill output template in `assets/`.
- **Rules:** cite source path and line for every failed assertion; read `references/` only for specific questions.

### Skill vs Related Components

| Component | Holds | Loaded When | Trigger | Best For |
| --- | --- | --- | --- | --- |
| **Skill** | Instructions + scripts + resources | Metadata always; body on activation | Model or user | Reusable procedures |
| **CLAUDE.md / AGENTS.md** | Project memory | Every session | Automatic | Conventions for every task |
| **Slash command** | Saved prompt | When typed | User | Repeatable prompts |
| **Subagent** | Own context, prompt, tools | When delegated | Parent agent | Isolated research, review, parallel work |
| **MCP server** | Tools, resources, prompts | Tool calls | Model | Access to external systems |
| **Hook** | Deterministic handler | Lifecycle events (never in context) | System event | Enforcement: block, validate, log |
| **Plugin** | Bundle of skills, commands, agents, hooks, MCP | Install time | Team config | Team distribution |

**Rules of thumb:**
- Knowledge or procedure -> **Skill**. System access -> **MCP / tool**. Must always happen -> **Hook**.
- Every task in repo -> **CLAUDE.md / AGENTS.md**. One kind of task -> **Skill**.
- Clean context or parallelism -> **Subagent** (which can itself use skills).

## Checkpoints

### S01 · Agent Skill anatomy

- **Concept:** Skill packaging
- **Definition:** `SKILL.md` provides reusable procedural knowledge.
- **Apply when:** Repeated specialist tasks.
- **How it works:** Metadata enables discovery; body and references provide procedures when needed.
- **Case study:** Code-review skill.
- **Best practice:** Keep scope clear and trigger description specific.
- **Core knowledge:** `name` (1–64 chars, lowercase/digits/hyphens, matches folder), `description` (≤1,024 chars, what + when), body (procedures, decision points, examples, resource links).

### S03 · Skill testing and safety

- **Concept:** Reusable skill quality
- **Definition:** Skills need repeatable checks and review.
- **Apply when:** Before team distribution.
- **How it works:** Regression tests, negative cases, and version control catch unsafe or broken behavior.
- **Case study:** Deployment skill refuses invalid environment.
- **Best practice:** Minimize privileges and review scripts.
- **Core knowledge:** Evaluation-driven skill development (no-skill baseline -> minimal skill -> measure -> iterate); trigger evals (should / should-not); outcome evals; supply-chain review of scripts and dependencies.

### S04 · Description and trigger engineering

- **Concept:** Skill discovery and activation
- **Definition:** The description is the routing signal matching user tasks against installed skills.
- **Apply when:** Skills never fire, fire wrongly, or compete with sibling skills.
- **How it works:** At startup the agent sees only metadata and activates the best match; explicit invocation (e.g., slash command) bypasses matching.
- **Case study:** `jmeter-plan-review` fires for "review my .jmx thread groups" and stays silent for "explain load testing".
- **Best practice:** Formula: what it does + when to use it (file types, verbs, domain nouns, user phrasings) + when not to use it.

### S05 · Skill runtime: tools, scripts and permissions

- **Concept:** Execution environment of a skill
- **Definition:** A skill does not run itself; the host agent reads it and executes scripts via its own tools. A skill's power equals the agent's tool permissions.
- **Apply when:** Skills shipping scripts, calling CLIs, or accessing files/network.
- **How it works:** Load `SKILL.md` -> follow steps -> run `scripts/x.py` via shell/code-exec -> only stdout/stderr enters context. `allowed-tools` (Claude Code) can pre-approve listed tools; API skills run in the code-execution container.
- **Case study:** PDF skill runs `scripts/fill_form.py`; deploy skill must not have production network access.
- **Best practice:** Pick degree of freedom deliberately: **high** (prose) for judgement, **medium** (pseudocode / parameterized script) for preferred patterns, **low** (exact script, no deviation) for fragile or destructive work.

### S06 · Skill instructions: workflows, checklists and feedback loops

- **Concept:** Procedural design inside `SKILL.md`
- **Definition:** Body encodes how an expert works: ordered steps, decision points, validation loops, and output templates.
- **Apply when:** Multi-step tasks where order drives quality.
- **How it works:** Checklist the agent ticks off; bounded validate -> fix -> re-validate loop; `assets/` templates; input -> output examples.
- **Case study:** Test-case generation: parse requirement -> draft -> validate schema -> fix (max 3 rounds) -> render template.
- **Best practice:** Write for a capable colleague: concise, consistent terminology, no time-sensitive claims, one recommended default instead of a menu.

### S07 · Skill distribution and lifecycle

- **Concept:** Skill as a governed team asset
- **Definition:** Skills are versioned, owned, reviewed, and retired like code.
- **Apply when:** Sharing across a team, repo, or org.
- **How it works:** Client locations: personal (`~/.claude/skills/`), project (`.claude/skills/`), plugin/marketplace bundles, app uploads, or API-managed skills. Changes go through PR review + evals before release.
- **Case study:** Publish `api-contract-testing` v1.2; deprecate v1.1 after evals prove better trigger precision.
- **Best practice:** Owner per skill, semantic version in `metadata`, changelog, release eval results, deprecation policy.

## Evaluation Gateway

- **Gate criteria:** Trigger precision and recall meet team threshold on ≥20 labelled prompts; outcome score beats baseline; peer review signed off scripts and permissions.
- **Infinite-loop guard:** Every validate -> fix loop caps rounds (e.g., 3) and defines what to report when hit; no circular reference chains.
- **Hallucination guard:** Instruct agent to ask or stop when required inputs are missing ("do not invent endpoints, paths, or field names"); scripts return real data.
- **Max-retries policy:** Script failures return actionable errors; retry at most 2 times with changed input; never auto-retry destructive scripts.
- **Architect key point:** A skill is a prompt plus code running with the agent's privileges — review it like both. Smallest skill that beats baseline wins.

## Outcome Checklist

- [ ] Spec-valid skill folder (`name` rules, `description` ≤1,024 chars, folder matches) (`S01`).
- [ ] Three-tier loading trace and `SKILL.md` under recommended size (`S02`).
- [ ] Trigger tests (should / should-not) pass and outcome beats no-skill baseline (`S03`, `S04`).
- [ ] Permission scope and degree of freedom documented for every script (`S05`).
- [ ] Bounded feedback loops and a default workflow in `SKILL.md` (`S06`).
- [ ] Owner, version, changelog, and release evaluation attached (`S07`).
