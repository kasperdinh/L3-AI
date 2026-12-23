# Advanced Techniques

Techniques for complex, multi-turn, or context-heavy scenarios.

## Persona / role-playing

**What:** Assign the model a specific role to control style, tone, vocabulary, behavior.
**When:** Need consistent voice; different answers for different audiences.
**How:** "Act as an expert financial analyst" / "seasoned technology journalist".

**Example:** Same technical question, 3 roles → 3 different answers:

- Customer support agent: general guidance, only about website.
- Product manager: emphasize strategic benefits.
- Sales engineer: deep technical specs, processor, security.

**Caveats:** Role-playing does not replace other requirements — still need behavior guidelines and conditional logic.
**Related:** [[06-applications]] (chatbot system prompts)

## Chaining prompts

**What:** Each prompt builds on the previous response within the same conversation.
**When:** Multi-step workflows where context carries forward.
**Example:** "these trends" in prompt 2 references output from prompt 1.
**Related:** [[02-techniques]] (multi-step), [[04-advanced]] (sustained context)

## Sustaining context

**What:** Maintain context across multiple sessions by referencing previously discussed parts.
**When:** Long-running projects, ongoing conversations.
**Related:** [[06-applications]] (chatbot external context)

## External context

**What:** Provide information the model wasn't trained on or can't know.
**When:** Model's knowledge cutoff is too old; information is non-public.

**Two reasons for missing info:**

1. Beyond knowledge cutoff (e.g., model trained 2021, asking about 2023 trends).
2. Non-public information (e.g., personal details).

**How to provide context:**

- **Sample conversations:** send example dialogues first (system + user + assistant messages). Disadvantage: needs many samples.
- **System prompt** (more effective): embed context into system_prompt — e.g., define company services in a variable, inject into system prompt.

**Limitation:** Suitable for relatively small contexts — LLMs have limits on context window. Large contexts need more complex techniques (RAG, etc.).
**Related:** [[06-applications]] (chatbot design)

## Iterative refinement (advanced)

**What:** Refine prompts based on output feedback.
**How:**

- Read response → identify specific gaps → add to next prompt.
- Example: team productivity → add remote teams + interruptions + time zones.
- Always combine 5 elements + SALT when iterating.
  **Related:** [[02-techniques]] (iterative refinement)

## Persona–Problem–Solution framework

**What:** Comprehensive framework for complex workflows.
**Structure:**

1. **Persona** — assign advisor/expert roles (e.g., Ray Dalio advisor + expert problem solver + prompt writer).
2. **Problem** — list client struggles, quote in quotation marks.
3. **Solution** — ultra-specific output structure: resources, mental models, reference books, even ask model to write prompt for itself.

## Sources

- _Understanding Prompt Engineering_ — Lessons 2, 9, 10
- _Prompt Engineering with the OpenAI API_ — Chapter 4
