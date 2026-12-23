# Theory Notes — Prompt Engineering

> Tóm tắt toàn bộ kiến thức trong `theory/` (00-index → 06-applications).
> Nguồn: _Understanding Prompt Engineering_ + _Prompt Engineering with the OpenAI API_.

---

## 1. Prompt engineering là gì?

- Thiết kế **prompt/instructions** gửi đến LLM để nhận phản hồi mong muốn.
- **Quality in → quality out**: prompt tốt → câu trả lời tốt; prompt kém → câu trả lời kém.
- Vừa là **nghệ thuật** (ngôn ngữ, tone, context) vừa là **khoa học** (hiểu giới hạn model).
- Là **quá trình lặp**: build → test → phân tích → refine. Hiếm khi thành công ngay lần đầu.

## 2. API basics (OpenAI)

- Endpoint chính: **chat completions** qua OpenAI Python package.
- **Message roles**: `system` (hành vi), `user` (prompt), `assistant` (response).
- **Params**: `temperature` (0–2, randomness), `max_tokens` (giới hạn cứng độ dài).

```python
def get_response(prompt):
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )
    return response.choices[0].message['content']
```

## 3. Ba nguyên tắc cốt lõi

| #   | Nguyên tắc                | Ý chính                                                                            |
| --- | ------------------------- | ---------------------------------------------------------------------------------- |
| a   | **Clear & precise**       | Dùng action verbs (`write`, `explain`); tránh vague verbs (`think`, `feel`, `try`) |
| b   | **Detailed instructions** | Chỉ rõ context, độ dài, format, style, audience                                    |
| c   | **Well-structured**       | Instructions + input data; dùng delimiters + f-strings                             |

**Ba đặc điểm prompt hiệu quả** (chi tiết hơn):

- **Clarity** — đủ context để giảm nhập nhằng
- **Specificity** — càng cụ thể càng gần kết quả mong muốn
- **Open-endedness** — để model khám phá kết quả không hiển nhiên

## 4. Các kỹ thuật prompting

### Few-shot family

| Kỹ thuật      | # Examples | Khi nào dùng                                           |
| ------------- | ---------- | ------------------------------------------------------ |
| **Zero-shot** | 0          | Task đơn giản, model đã biết cách làm                  |
| **One-shot**  | 1          | Kiểm soát format/style với chi phí thấp                |
| **Few-shot**  | ≥2         | Task phức tạp cần context; classification; mimic style |

- Với chat model: examples là **previous conversations** (user → assistant), câu hỏi mới chỉ là `user` message cuối.
- Multi-category classification: cần ít nhất 1 example cho mỗi class.

### Chain-of-thought (CoT)

- Yêu cầu model **trình bày các bước suy luận** trước câu trả lời cuối.
- Hữu ích cho bài toán suy luận phức tạp → kết quả kiểm chứng được.
- **Khác multi-step**: multi-step đưa steps vào prompt; CoT yêu cầu model **tự sinh** steps trong output.
- **Hạn chế**: 1 bước sai → kết quả sai → cần self-consistency.

### Self-consistency

- Sinh **nhiều CoT responses** (vd: "3 independent experts") → **majority vote** chọn đáp án phổ biến nhất.
- Khắc phục lỗi single-CoT.

### Multi-step prompting

- Chia mục tiêu thành các bước tuần tự — giống **bản đồ kho báu**.
- Hữu ích cho: task tuần tự (viết blog từ outline), task nhận thức (check code).
- **vs Few-shot**: Steps = instructions (roadmap); Shots = examples (generalization).

### Iterative refinement

- Quy trình: build prompt → test → phân tích output → refine → repeat.
- Ví dụ: "Generate Excel file" → model không làm được → "generate a table that can be copied into Excel".
- Áp dụng cho mọi loại prompt: refine examples, steps, problem descriptions.

## 5. Output control — SALT + 5 Elements

### 5 Elements của prompt hiệu quả

1. **Instructions** — chỉ dẫn rõ ràng
2. **Persona** — vai trò của model
3. **Output format** — checklist, summary, chi tiết...
4. **Context** — thông tin nền
5. **Examples** — để model học style/tone

### SALT framework (kiểm soát output)

| Letter | Dimension | Controls        | Ví dụ                                       |
| ------ | --------- | --------------- | ------------------------------------------- |
| **S**  | Style     | Cấu trúc output | "List planets" vs "Describe solar system"   |
| **A**  | Audience  | Đối tượng đọc   | "Explain like I'm 5" vs experts             |
| **L**  | Length    | Độ dài          | Tóm tắt ngắn vs phân tích sâu; haiku 3 dòng |
| **T**  | Tone      | Giọng điệu      | Formal, casual, playful                     |

### Structured outputs

LLM không tự sinh structured output — phải yêu cầu rõ:

- **Tables**: chỉ rõ tên cột
- **Lists**: numbered vs unnumbered
- **Headings/subheadings** cho paragraphs
- **Custom format**: tách prompt thành instructions + format + input

### Conditional prompts

Logic if-else trong prompt:

- "If text is English → generate title; else → 'I only understand English'"
- Multi-condition: chỉ tạo title nếu English **và** chứa keyword "technology"

### Delimiters & formatting

- Dùng `---`, backticks, brackets để tách instructions/context/examples/input
- Markdown: `#` headers, `**bold**` nhấn mạnh
- Quotation marks phân biệt reference cụ thể vs chung chung
- Python f-strings nhúng biến vào prompt

## 6. Advanced techniques

### Persona / role-playing

- Gán vai trò cụ thể để kiểm soát style, tone, vocabulary.
- Cùng 1 câu hỏi kỹ thuật, 3 vai trò → 3 câu trả lời khác nhau:
  - Customer support: hướng dẫn chung
  - Product manager: strategic benefits
  - Sales engineer: technical specs sâu
- **Không thay thế** behavior guidelines — vẫn cần conditional logic.

### Chaining prompts

- Mỗi prompt xây trên response trước trong cùng conversation.
- "these trends" ở prompt 2 tham chiếu output prompt 1.

### Sustaining context

- Duy trì context qua nhiều session bằng cách tham chiếu phần đã bàn.

### External context

LLM chỉ biết những gì đã train — cần cung cấp context bổ sung:

**2 lý do thiếu thông tin:**

1. Vượt knowledge cutoff (model train 2021, hỏi trend 2023)
2. Thông tin không public (personal info)

**Cách cung cấp:**

- **Sample conversations**: gửi ví dụ dialogues trước — nhược điểm: cần nhiều mẫu
- **System prompt** (hiệu quả hơn): nhúng context vào system_prompt

**Giới hạn**: phù hợp context nhỏ; context lớn cần kỹ thuật phức tạp hơn (RAG).

### Persona–Problem–Solution framework

Framework cho workflow phức tạp:

1. **Persona** — advisor/expert roles (vd: Ray Dalio advisor + problem solver + prompt writer)
2. **Problem** — list struggles, quote trong ngoặc kép
3. **Solution** — output structure siêu cụ thể: resources, mental models, reference books, thậm chí yêu cầu model tự viết prompt

## 7. Đánh giá output — LARF

| Letter | Dimension           | Kiểm tra                  | Ví dụ fail                                                             |
| ------ | ------------------- | ------------------------- | ---------------------------------------------------------------------- |
| **L**  | Logical consistency | Mạch lạc, không mâu thuẫn | "Solar panels require minimal maintenance" ở cả benefits lẫn drawbacks |
| **A**  | Accuracy            | Đúng sự thật              | "Buzz Aldrin walked on moon" — sai, người đầu tiên là Neil Armstrong   |
| **R**  | Relevance           | Đúng context câu hỏi      | Great Wall of China không thuộc Paris                                  |
| **F**  | Factual correctness | Vượt knowledge cutoff     | Chỉ cite nguồn đáng tin; dùng ChatGPT Plus browser cho info mới        |

## 8. Giới hạn của model

| Giới hạn           | Mô tả                          | Ví dụ                                                   |
| ------------------ | ------------------------------ | ------------------------------------------------------- |
| **Reversal curse** | Quan hệ 2 chiều không đối xứng | "Tom Cruise's mother?" ✓ / "Mary Lee Pfeiffer's son?" ✗ |
| **Bias**           | Hấp thụ định kiến từ data      | Model khuếch đại stereotype                             |
| **Hallucination**  | Tự tin nói sai                 | Violet Jessop "sole survivor" Titanic — sai             |
| **Overfitting**    | Lặp data training              | 90% trong 1.008 jokes giống nhau                        |

**Mitigation:**

- Hallucination → hỏi "provide sources" để model tự sửa
- Overfitting → ưu tiên task incremental (tóm tắt, trả lời, mimic style) thay vì task cần "creative leap"

## 9. Applications theo task

### Text summarization

- Nén text giữ nguyên ý chính
- Prompt cần chỉ rõ: output limits, output structure, summarization focus
- Ứng dụng: finance reports, marketing feedback

### Text expansion

- Sinh text từ bullet points ngắn
- Ứng dụng: soạn email, mô tả dịch vụ

### Text transformation

- **Translation**: chỉ rõ input/output languages; có thể dịch 1→nhiều
- **Tone adjustment**: informal→formal, technical→non-technical
- **Writing improvement**: proofreading (không đổi cấu trúc) vs proofread+restructure (đổi cấu trúc giữ ý nghĩa)
- **Multiple transformations**: multi-step prompt (Step 1 proofread → Step 2 rewrite tone)

### Text classification

- Gán category cho text (sentiment: positive/negative/neutral)
- Chỉ rõ categories + output format
- Multi-label: "up to N classes"

### Entity extraction

- Trích xuất names, places, organizations, dates
- Complex structure → few-shot với ví dụ ticket → entities

### Code generation & explanation

- Prompt cần: problem description, language, format (script/function/class)
- Có thể dùng input-output examples thay mô tả
- **Code modification**: script→function, thêm input/validation/error handling
- **Code explanation**: ngắn ("one-sentence") vs chi tiết (CoT "think step by step")

### Chatbot development

- **System messages**: định nghĩa purpose, response guidelines, behavior guidance
- **Role-playing**: chatbot đóng vai nhân vật cụ thể
- **External context**: nhúng context vào system_prompt (hiệu quả hơn sample conversations)
- **Giới hạn**: context window hữu hạn; context lớn cần kỹ thuật phức tạp hơn

## 10. Nguyên tắc xuyên suốt

1. **Prompt engineering cải thiện performance nhưng không đảm bảo** kết quả mong muốn.
2. **Luôn review kỹ output** về accuracy và bias — không dùng mù quáng.
3. **Ưu tiên task incremental** thay vì task cần "creative leap" đột ngột.
4. **Kết hợp 5 Elements + SALT** khi iterate.
5. **ChatGPT bổ sung, không thay thế** sự sáng tạo của bạn.
