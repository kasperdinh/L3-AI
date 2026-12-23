# Evaluation & Model Limitations

How to evaluate outputs and understand where models fail.

## LARF framework

Quick mnemonic for evaluating responses:

| Letter | Dimension           | What it checks              | Example of failure                                                                      |
| ------ | ------------------- | --------------------------- | --------------------------------------------------------------------------------------- |
| **L**  | Logical consistency | Coherent, no contradictions | "Solar panels require minimal maintenance" appears in both benefits and drawbacks       |
| **A**  | Accuracy            | Factually correct           | "Buzz Aldrin walked on the moon" — wrong, question asked who was first = Neil Armstrong |
| **R**  | Relevance           | Matches question context    | The Great Wall of China doesn't belong to Paris                                         |
| **F**  | Factual correctness | Surpasses knowledge cutoff  | Ask model to only cite reliable sources; use ChatGPT Plus browser for new info          |

Always evaluate output with LARF before using.

## Model limitations

### Reversal curse

Model knows "Tom Cruise's mother?" → correct. But "Mary Lee Pfeiffer's son?" → doesn't know.
**Lesson:** Bidirectional relationships aren't always learned.

### Bias

Model absorbs and amplifies stereotypes from internet training data.
**Lesson:** Always review for bias; don't use blindly.

### Hallucination

Model confidently states false information (e.g., Violet Jessop as "sole survivor" of Titanic — wrong).
**Mitigation:** Ask "provide sources" — often makes model self-correct.

### Overfitting

Model repeats training data — 90% of 1,008 jokes are identical.
**Lesson:** Model is weak at discontinuous tasks needing "creative leap"; prioritize incremental tasks (summarize, answer, mimic style).

## Related

- [[01-fundamentals]] — prompt quality principles
- [[02-techniques]] — techniques to improve outputs
- [[03-output-control]] — SALT for controlling outputs

## Sources

- _Understanding Prompt Engineering_ — Lessons 5, 8
