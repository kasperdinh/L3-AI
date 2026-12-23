# Prompt Engineering — Knowledge Base Index

Notes on prompt engineering, organized by topic rather than by source material.

## How to use

- Each technique follows the same template: **What / When to use / How / Example / Caveats / Related**.
- `[[wikilinks]]` connect related concepts — start anywhere and navigate.
- Sources are noted at the bottom of each file for traceability.

## Map

### Fundamentals

- [[01-fundamentals]] — what prompt engineering is, message roles, API parameters, core principles (clear, specific, structured)

### Techniques

- [[02-techniques]] — zero/one/few-shot, chain-of-thought, self-consistency, multi-step prompting

### Output control

- [[03-output-control]] — SALT framework (Style, Audience, Length, Tone), structured outputs, delimiters, prompt formatting

### Advanced

- [[04-advanced]] — persona/role-play, chaining, external context, system prompts, iterative refinement

### Evaluation & limits

- [[05-evaluation]] — LARF framework, model limitations (bias, hallucination, overfitting, reversal curse)

### Applications

- [[06-applications]] — summarization, expansion, translation, classification, entity extraction, code generation, chatbot design

## Core frameworks (quick reference)

| Framework                | Purpose                        | File                  |
| ------------------------ | ------------------------------ | --------------------- |
| 5 Elements               | Anatomy of an effective prompt | [[03-output-control]] |
| SALT                     | Controlling output style       | [[03-output-control]] |
| LARF                     | Evaluating responses           | [[05-evaluation]]     |
| Persona–Problem–Solution | Complex workflow design        | [[04-advanced]]       |
