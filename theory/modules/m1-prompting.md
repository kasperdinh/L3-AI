# 1 · Prompting — Reliable, Robust Model Instructions

> **Expected outcome:** Reliable and robust model instructions.  
> **Category:** Building block · **Source:** [roadmap-m1](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m1)  
> **Deep dive:** [prompting-handbook.md](../deep-dives/prompting-handbook.md)

## Flow

```mermaid
flowchart LR
    P01["P01 · Instruction + context"] --> P02["P02 · Few-shot examples"]
    P02 --> P03["P03 · Prompt robustness"]
    P03 --> V["Validate output (schema)"]
    V -->|"valid"| G["Evaluation gateway"]
    V -->|"still invalid after 2 tries"| F["Fail visibly"]
    V -->|"refine prompt"| P01
    G -->|"pass"| N["Next: 2 · Skill"]
```

## Checkpoints

### P01 · Instruction and context design

- **Concept:** Prompt composition
- **Definition:** Instructions and context constrain model output.
- **Apply when:** Structured generation.
- **How it works:** Task, context, constraints, and output format guide the model response.
- **Case study:** Extract acceptance criteria as JSON.
- **Best practice:** Use explicit, testable instructions.
- **Core knowledge:** System prompt vs user turn; XML tags to separate instructions, context, and data; long documents first, question last; state the reason behind each constraint; positive instructions ("do X") rather than only prohibitions.

### P02 · Few-shot examples

- **Concept:** In-context examples
- **Definition:** Examples communicate desired behavior.
- **Apply when:** Inconsistent output formatting.
- **How it works:** Representative examples guide model patterns; fixed evaluations compare revisions.
- **Case study:** Classify bug reports.
- **Best practice:** Use diverse examples and holdout cases.
- **Core knowledge:** 3–5 diverse examples wrapped in `<example>` tags; examples match the exact output format; examples kept separate from instructions; step-by-step reasoning or extended thinking for reasoning-heavy tasks.

### P03 · Prompt robustness

- **Concept:** Instruction boundary protection
- **Definition:** Untrusted text must not override trusted instructions.
- **Apply when:** Document and tool-output processing.
- **How it works:** Trusted instructions remain separate from data; adversarial tests and validators detect overrides.
- **Case study:** Malicious instruction inside retrieved ticket.
- **Best practice:** Validate structured outputs and test injections.
- **Core knowledge:** Direct vs indirect prompt injection; jailbreak vs injection; the "lethal trifecta" (private data + untrusted content + an outbound channel); allow-lists and output validation.

## Runtime & Design Notes

- **Validate the output:** Check structured output with a schema or validator — never trust text just because it reads fluently. On failure, re-prompt with the exact validation error (max 2 attempts).
- **Fail visibly:** After the retry cap, terminate with an explicit error status instead of open-ended self-correction loops. Never resend an identical prompt expecting a different result.

## Evaluation Gateway

- **Gate criteria:** ≥90% schema-valid outputs on the evaluation set (team-defined threshold); measurable gain over the previous prompt version on the holdout set.
- **Infinite-loop guard:** Re-prompt-on-validation-error runs at most 1–2 times, then fails visibly.
- **Hallucination guard:** Allow "unknown / not in context"; quote or cite supplied documents; include unanswerable cases in evaluation.
- **Max-retries policy:** Malformed output -> re-prompt with exact validation error, max 2 attempts; never resend an identical prompt.
- **Architect key point:** Prompts are code — versioned, reviewed, evaluated, pinned to a model. Security rules live in code and permissions, not in prose.

## Outcome Checklist

- [ ] Writes prompts with separated instructions, context, and data (XML tags) and an explicit output contract (`P01`).
- [ ] Builds a diverse few-shot set and proves improvement on an unchanged holdout set (`P02`).
- [ ] Runs an injection test matrix and documents which controls are code-enforced (`P03`).
- [ ] Validates structured output with a schema before any downstream use.
