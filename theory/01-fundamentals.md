# Fundamentals

## What is prompt engineering?

Designing prompts/instructions sent to LLMs to get desired responses. Quality in → quality out: a high-quality prompt produces high-quality answers; a poor prompt produces poor answers.

**Art and science**: the art is language, tone, context; the science is understanding model limitations and strategy.

A good prompt doesn't just answer a question — it creates iterative dialogue, connects multiple tasks, and combines creativity with technical constraints.

## Prompt engineering is iterative

Prompt engineering is a "sparring" back-and-forth with the model:

- Share ideas and examples so the model learns your style and preferences.
- First outputs are rarely perfect — add context and iterate.
- Like kneading clay: each refinement makes output more accurate.

## API basics (OpenAI)

- Use the OpenAI Python package; main endpoint for chat is **chat completions**.
- No API key required for learning purposes.

### Message roles

| Role        | Purpose                                                        |
| ----------- | -------------------------------------------------------------- |
| `system`    | Guides how the model should behave throughout the conversation |
| `user`      | Prompt from the user                                           |
| `assistant` | Response from the model                                        |

### Control parameters

- `temperature` (0–2): response randomness. `0` = deterministic, `2` = highly random.
- `max_tokens`: hard limit on response length (may cut sentences mid-way).

### Basic call

```python
def get_response(prompt):
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )
    return response.choices[0].message['content']
```

Improving the prompt = changing the prompt passed to the function. Example: "Explain prompt engineering to a 5-year-old" produces simpler output.

## Three core principles

### a) Clear and precise prompts

Like giving directions — choose the simplest, most effective path.

- **Use action verbs**: `write`, `complete`, `explain`, `describe`, `evaluate`.
- **Avoid vague verbs**: `understand`, `think`, `feel`, `try`, `know`.
- Example: "think about deforestation" → vague. Better: "propose strategies to reduce deforestation".

### b) Detailed and precise instructions

Specify context, output length, format, style, and target audience.

- "Tell us about dogs" → too broad.
- "Describe the behavior and characteristics of Golden Retrievers" → more accurate.

**Limit output length**:

- `max_tokens`: hard cut, may truncate sentences.
- "Max X words/sentences" in prompt: soft limit, ensures complete sentences.

### c) Well-structured prompts

Consist of **instructions + input data** (e.g., summarize a passage).

- Place instructions at the beginning.
- Use **delimiters** (parentheses, brackets, backticks, triple backticks) to wrap input; name the delimiter so the model can locate it.
- Use Python **f-strings** to embed variables:

````python
text = "..."
prompt = f"```{text}```"
````

## Related

- [[02-techniques]] — specific prompting techniques
- [[03-output-control]] — SALT, structured output, delimiters
- [[05-evaluation]] — LARF for evaluating outputs

## Sources

- _Understanding Prompt Engineering_ — Lessons 1, 3
- _Prompt Engineering with the OpenAI API_ — Chapter 1, sections 1–2
