# Applications

Real-world use cases organized by task type.

## Text summarization

Compress text into concise version preserving key ideas.

**Applications:** Finance (summarize long reports), marketing (customer feedback → insights).

**Effective prompt must specify:**

- **Output limits:** number of sentences/words/characters ("one sentence", "three sentences").
- **Output structure:** format ("three bullet points at most").
- **Summarization focus:** aspect to focus on ("key features and user experience").

**Related:** [[03-output-control]] (SALT), [[05-evaluation]] (LARF)

## Text expansion

Opposite of summarization — generate text from short ideas/bullet points.

**Applications:** Composing emails, writing service descriptions.

**Sample prompt:** "Expand delimited text, highlight key focus areas, specify tone, length, structure, audience".

**Example:** Bullet points about social media services → professional 2-sentence description.

## Text transformation

Change text into new text **preserving information**.

**Applications:** Translation, tone adjustment, writing improvement.

### Language translation

- Specify input/output languages.
- If input language unknown → ask model to identify first.
- Can translate one text into multiple languages at once.

### Tone adjustment

Rewrite according to business needs (formal, persuasive, suitable for audience).

**Example:** Change informal → formal; rewrite for non-technical audience.

### Writing improvement

- **Proofreading:** fix spelling/grammar/punctuation **without changing structure**.
- **Proofread + restructure:** improve clarity, flow, coherence — change structure but preserve meaning.

### Multiple transformations

Use multi-step prompts — e.g., Step 1 proofread, Step 2 rewrite professional tone.

**Related:** [[02-techniques]] (multi-step)

## Text classification

Assign one of multiple categories to text (e.g., sentiment: positive/negative/neutral).

- Specify categories + output format ("one-word response").
- If categories not specified → model uses internal knowledge (OK for basic sentiment, complex cases should specify).
- Text may belong to multiple classes → ask model to list up to N classes ("up to three emotions").

**Related:** [[02-techniques]] (few-shot)

## Entity extraction

Extract specific entities (names, places, organizations, dates...).

- Specify entities to extract + output format (unordered list).
- Complex structure → use **few-shot prompts** with examples of ticket → extracted entities.

**Related:** [[02-techniques]] (few-shot)

## Code generation & explanation

### Code generation

Generate code solving a problem. Prompt needs:

- Problem description
- Target programming language
- Desired format (script/function/class)

**Example:** Python function `calculate_average_sales(quarterly_sales)`.

- Can use **input-output examples** instead of problem description → model infers logic.
- **Code modification:** turn script into function, add interactive input, validation, error handling — combine multiple modifications in 1 prompt.

### Code explanation

Specify explanation length:

- **Short:** "one-sentence explanation" → high-level summary.
- **Detailed:** use CoT ("think step by step") → model explains each chunk.

**Related:** [[02-techniques]] (CoT, few-shot)

## Chatbot development

Prompt engineering is critical because **you can't predict every user question**.

### System messages

System message is the key to building chatbots:

- **Chatbot purpose:** clearly define what it does (e.g., financial chatbot) → "Who are you?" gets correct answer.
- **Response guidelines:** target audience, tone, output length, output structure.
- **Behavior guidance:** conditional prompts — e.g., financial chatbot only answers finance questions, others → "Sorry, I only know about finance".

```python
def get_response(system_prompt, user_prompt):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    # Call OpenAI API, return response
```

### Role-playing prompts

Ask chatbot to **act as a specific character** — adjust tone, vocabulary, behavior.

**Example:** Same technical question, 3 roles → 3 different answers (see [[04-advanced]]).

**Implementation:** "Act as an expert financial analyst" / "seasoned technology journalist".

**Caveats:** Role-playing doesn't replace other requirements — still need behavior guidelines, conditional logic.

### External context

LLM pre-trained only knows what it was trained on — provide additional context for missing info.

**Two reasons for missing info:**

1. Beyond knowledge cutoff (e.g., model trained 2021, asking about 2023 trends).
2. Non-public information (e.g., personal details).

**How to provide context:**

- **Sample conversations:** send example dialogues first. Disadvantage: needs many samples.
- **System prompt** (more effective): embed context into system_prompt — e.g., define company services in a variable.

**Limitation:** Suitable for relatively small contexts — LLMs have context window limits. Large contexts need more complex techniques.

**Related:** [[04-advanced]] (external context)

## Sources

- _Understanding Prompt Engineering_ — Lessons 1, 9
- _Prompt Engineering with the OpenAI API_ — Chapters 3–4
