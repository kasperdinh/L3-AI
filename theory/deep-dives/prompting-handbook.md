# Prompting Handbook (`PE-01`–`PE-18` & Fundamentals)

> Consolidated study handbook merging the core Prompt Engineering notes (`01–06`) with the 18 production topics (`PE-01..PE-18`). Pair with [Module 1 · Prompting](../modules/m1-prompting.md) for checkpoints and evaluation gateway criteria.

## 1. Fundamentals & API Basics

Designing prompts to reliably steer LLM outputs: **quality in -> quality out**. It blends **art** (language, tone, context) and **science** (model limits, structure, evaluation), and is always **iterative** (build -> test -> analyze -> refine).

### Message Roles (`PE-03`)

| Role | Purpose |
| --- | --- |
| `system` | Standing operator brief: behavior, constraints, perspective, output rules |
| `user` | Per-request prompt and untrusted input data |
| `assistant` | Model response (or worked example turns in few-shot chat) |

### Control Parameters & Minimal Call

- `temperature` (`0–2`): randomness (`0` = deterministic, higher = more varied).
- `max_tokens`: hard output limit (may truncate mid-sentence); prefer pairing with soft limits in the prompt ("max 3 sentences").

```python
from openai import OpenAI

client = OpenAI()

def get_response(system_prompt: str, user_prompt: str) -> str:
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0,
    )
    return resp.choices[0].message.content or ""
```

### Three Core Principles (`PE-04`)

1. **Clear & precise:** use action verbs (`write`, `extract`, `explain`, `evaluate`); avoid vague verbs (`think`, `feel`, `try`, `know`).
2. **Detailed & specific:** state context, length, format, style, and audience ("Describe Golden Retriever behavior" vs "Tell us about dogs"). Write like a brief for a capable colleague with a measurable bar.
3. **Well-structured:** separate instructions from input data using clear delimiters; place instructions first (or long docs first, question last).

## 2. Anatomy & Output Control

### Six Production Quality Levers (`PE-01`, `PE-02`)

| Lever | Controls |
| --- | --- |
| **Instructions** | Task, success bar, constraints, tone |
| **Context** | Background docs, data, reason behind each constraint |
| **Examples** | 3–5 diverse cases including edge cases |
| **Output contract** | Schema, length, format, tags |
| **Reasoning** | Thinking budget, effort level, chains, tools |
| **Evaluation** | Fixed test set, graders, versioning, A/B comparison |

### 5 Elements & Effective Traits

- **5 Elements:** Instructions, Persona, Output format, Context, Examples.
- **3 Traits:** **Clarity** (low ambiguity), **Specificity** (precise, no bloat), **Open-endedness** (where creative exploration is desired).

### SALT Framework

| Letter | Dimension | What It Controls | Example |
| --- | --- | --- | --- |
| **S** | Style | Structure / framework | "List the planets" vs "Describe the solar system" |
| **A** | Audience | Target reader | "Explain like I'm 5" vs domain experts |
| **L** | Length | Output size | 1-sentence summary vs deep analysis; 3-line haiku |
| **T** | Tone | Mood / voice | Formal, casual, playful |

### Structured Outputs & Conditional Logic (`PE-12`)

- Request structure explicitly: tables (column names), lists (ordered vs unordered), headings, or custom sections.
- **When code consumes the output:** use schema validation / JSON mode instead of merely "asking" for JSON in prose.
- **Conditional prompts:** embed explicit if/else rules (e.g., "If input is English and mentions `technology`, generate a title; otherwise return `keyword not found`").

### Delimiters, XML Tags & Templates (`PE-06`, `PE-18`)

- Wrap instructions, context, examples, and untrusted input in distinct delimiters (XML tags like `<context>`, `<data>`, `<example>`, triple backticks, or `---`) to reduce prompt injection and ambiguity.
- Use Markdown headers/`**bold**` for hierarchy and quotation marks to distinguish exact references from general terms.
- Separate **fixed prompt templates** from per-request variables (e.g., f-strings or template engines); version and test templates like code.

## 3. Core Prompting Techniques

### Zero / One / Few-Shot (`PE-05`)

| Technique | Examples | When to Use |
| --- | --- | --- |
| **Zero-shot** | 0 | Simple tasks with clear instructions |
| **One-shot** | 1 | Lightweight format or style control |
| **Few-shot** | ≥2 (typically 3–5) | Complex tasks, classification (≥1 example per class), strict style/format matching |

- In chat models, examples can be passed as alternating `user` / `assistant` turns or wrapped in `<example>` tags.
- Too few -> poor generalization; too many -> higher token cost and context bloat.

### Chain-of-Thought (`PE-07`) & Thinking Models (`PE-08`)

- **CoT:** ask the model to show intermediate reasoning steps before answering; useful for math, logic, and verifiable reasoning. One wrong step cascades -> pair with self-consistency or code verification.
- **CoT vs Multi-step:** multi-step puts the steps **in the prompt**; CoT has the model **generate** reasoning steps in the output.
- **Thinking models & effort:** use adaptive thinking and tune effort level to balance accuracy, latency, and cost.

### Self-Consistency (`PE-10`)

- Generate multiple independent reasoning paths (e.g., sampling or "3 independent experts") and take a majority vote / ensemble on the final answer for high-stakes tasks.

### Multi-Step Decomposition & Prompt Chaining (`PE-09`)

- Split complex goals into sequential steps (roadmap) or separate focused prompts where each stage validates output before feeding the next.
- **Multi-step vs Few-shot:** steps are *instructions* (roadmap); shots are *examples* (pattern generalization).

### ReAct & Tool-Use Prompting (`PE-11`)

- Interleave reasoning and tool calls: `Thought -> Action -> Observation`. See [Module 3 · Tool Calling & MCP](../modules/m3-tool-calling-mcp.md) and [Module 4 · Agent](../modules/m4-agent.md).

## 4. Advanced Context & Production Concerns

### Persona / Role-Playing (`PE-13`)

- Assign a role in the `system` prompt to calibrate perspective, vocabulary, and tone (e.g., support agent vs PM vs sales engineer answering the same question differently).
- Use sparingly — persona does **not** replace behavioral constraints or conditional logic.
- **Persona–Problem–Solution** (complex advisory workflows): (1) **Persona** (expert role), (2) **Problem** (quoted user pain points), (3) **Solution** (explicit structure: mental models, references, concrete steps).

### External & Long-Context Prompting (`PE-14`)

- Models lack info for two reasons: **past knowledge cutoff** and **private/non-public data**.
- Provide small context via the `system` prompt (more compact and reliable than long sample conversations) and sustain state across turns by summarizing prior decisions.
- **Long context:** large windows (up to ~1M tokens) can hold entire repos or doc sets, but suffer from *lost-in-the-middle* degradation — put key docs first, question last, and point explicitly to critical sections. When corpus size, latency, or injection surface matters, switch to RAG (see [Module 9 · RAG](../modules/m9-rag.md)).

### RAG Prompts & Citations (`PE-15`)

- Ground responses strictly in retrieved chunks (with `id`, `title`, and date metadata), require quote-then-answer or native citations, keep retrieved text in the `user`/`tool` turn, define exact not-found wording, and prefer the most recent chunk on conflicts. See [rag-topics.md](rag-topics.md) (`RAG-14`, `RAG-15`).

### Reducing Hallucinations (`PE-16`)

- Combine grounding + citations, explicit permission to say "unknown / not in context", lower `temperature`, and deterministic verification (schemas, tool evidence, tests).

### Image & Multimodal (`PE-17`)

- For screenshots, charts, scans, and photos, explicitly state what to extract, how to handle illegible regions, and the exact output schema.

## 5. Evaluation & Model Limitations

### LARF Evaluation Framework

| Letter | Dimension | What It Checks | Failure Example |
| --- | --- | --- | --- |
| **L** | Logical consistency | Coherent, no self-contradictions | "Minimal maintenance" listed as both pro and con |
| **A** | Accuracy | Factually correct | Naming Buzz Aldrin as first person on the Moon |
| **R** | Relevance | Matches question context | Placing the Great Wall of China in Paris |
| **F** | Factual correctness | Respects knowledge cutoff / sources | Stating stale or uncited claims without verification |

### Core Model Limitations

| Limitation | Pattern | Mitigation |
| --- | --- | --- |
| **Reversal curse** | Knows `A -> B` ("Tom Cruise's mother?") but fails `B -> A` | Supply context explicitly; do not assume symmetry |
| **Bias** | Absorbs and amplifies stereotypes from training data | Review outputs; add fairness checks on sensitive tasks |
| **Hallucination** | Confidently fabricates facts | Require citations/sources, allow abstaining, verify via tools |
| **Overfitting** | Repeats memorized patterns (weak at radical creative leaps) | Prefer incremental tasks (summarize, transform, classify) |

## 6. Task Applications

| Task | Key Prompt Requirements | Primary Techniques |
| --- | --- | --- |
| **Summarization** | Output limit (words/bullets), structure, focus aspect | SALT, Delimiters |
| **Expansion** | Expand short bullets specifying tone, length, audience, focus | SALT, Persona |
| **Transformation** | Specify source/target language (auto-detect if unknown), tone target, proofreading (keep structure) vs restructuring (preserve meaning) | Multi-step chaining |
| **Classification** | Explicit categories, exact output label format, multi-label cap ("up to N") | Few-shot (≥1/class), Schema |
| **Entity extraction** | Exact entity list (names, dates, orgs), output schema | Few-shot, JSON mode |
| **Code generation / explanation** | Problem spec (or I/O examples), language, format (function/class); short (1 sentence) vs detailed step-by-step | CoT, Few-shot |
| **Chatbot design** | `system` prompt defining purpose, response guidelines, and out-of-scope fallback; pair with [Persona](#persona--role-playing-pe-13) and [External / Long Context](#external--long-context-prompting-pe-14) | System prompt, Conditional rules |

## Sources

- *Understanding Prompt Engineering* (Lessons 1–10)
- *Prompt Engineering with the OpenAI API* (Chapters 1–4)
- *L2c → L3a Technical Skills Roadmap v1.1* (`PE-01..PE-18`)
