# Output Control

Frameworks and techniques for controlling what the model produces.

## 5 Elements of an effective prompt

1. **Instructions** — clear guidance on what to do.
2. **Persona** — model's role (e.g., "J.K. Rowling writing a short story about magic").
3. **Output format** — checklist, summary, detailed explanation, etc.
4. **Context** — background information (transcript, data, situation).
5. **Examples** — examples for the model to learn style/tone (especially for mimicking personal writing style).

A prompt is not just a simple question ("make this better", "summarise this").

**Three characteristics of effective prompts:**

- **Clarity** — enough context to reduce ambiguity ("monarch of Denmark" vs "monarch").
- **Specificity** — the more specific, the closer to desired results; avoid excess info.
- **Open-endedness** — let the model explore non-obvious results.

## SALT framework

Quick mnemonic for output control:

| Letter | Dimension | What it controls           | Example                                           |
| ------ | --------- | -------------------------- | ------------------------------------------------- |
| **S**  | Style     | Output structure/framework | "List the planets" vs "Describe the solar system" |
| **A**  | Audience  | Target reader              | "Explain like I'm 5" vs explain to experts        |
| **L**  | Length    | Output size                | Brief summary vs deep analysis; haiku 3 lines     |
| **T**  | Tone      | Mood/voice                 | Formal, casual, playful                           |

## Structured outputs

LLMs don't automatically generate structured output — must request explicitly.

- **Tables:** specify column names (e.g., "title" and "rating" for 5 action movies).
- **Lists:** specify numbered vs unnumbered (ordered/unordered).
- **Structured paragraphs:** request clear headings/subheadings.
- **Custom format:** split prompt into parts (instructions + format + input), combine.

## Conditional prompts

If-else logic inside prompts:

- "If text is in English, generate a title; otherwise, say 'I only understand English'."
- Multiple conditions: "only create a title if text is English **and** contains keyword 'technology'; otherwise → 'keyword not found'".

## Delimiters & formatting

- Use **delimiters** (parentheses, brackets, backticks, triple backticks, `---`) to separate instructions/context/examples/input.
- Helps the model process each part independently and structure output clearly.
- Use **Markdown** for emphasis: `#` headers, `**bold**` for key points.
- Use **quotation marks** to distinguish specific references vs general ("Great Expectations" = Dickens novel).
- Use Python **f-strings** to embed variables into prompts.

## Related

- [[01-fundamentals]] — core principles
- [[02-techniques]] — prompting techniques
- [[05-evaluation]] — LARF for evaluating outputs

## Sources

- _Understanding Prompt Engineering_ — Lessons 3, 4, 6
- _Prompt Engineering with the OpenAI API_ — Chapter 1, sections 2–3
