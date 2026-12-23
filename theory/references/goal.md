**Goal:** Nắm vững cách dùng và tùy biến AI code assistant (Copilot / Codex / Claude Code) theo checklist G1–G9. G9 là phần mở rộng.

**Focus:**

- Bộ agent (skill, MCP, agent, workflow, eval): \~70% công sức
- Project code: \~30% công sức, là nơi test apply bộ agent. Tránh project phức tạp, vì sẽ tốn thời gian vào nghiệp vụ, framework, deploy mà không học thêm được G1–G9.

**Deliverables:**

- Nắm lý thuyết: giải thích được từng mục G1–G9 và nơi nó xuất hiện trong AI code assistant. Có note lại main points trong quá trình học lý thuyết.
- Bộ agent gồm các sản phẩm để chứng minh trong bảng bên dưới.
- Project mẫu nhỏ, code được sinh ra nhờ AI, dùng làm môi trường thử cho bộ agent và trình bày quá trình áp dụng checklist.

**Approach:**

- Mỗi member làm 1 repo riêng, để không phải resolve conflict và đi nhanh hơn.
- Có thể dùng gói free trước (GitHub Copilot, Cursor, Devin, Antigravity, …). Khi nào cần thì mua gói trả phí. Lượng gen code không nhiều.

**Checklist:**

| Checklist            | Liên quan với AI code assistant | Ví dụ trong Copilot / Codex / Claude Code                                                                      | Sản phẩm để chứng minh                                                                    |
| -------------------- | ------------------------------- | -------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| G1 Prompting         | ✅ Rất cao                      | Viết yêu cầu rõ ràng, file hướng dẫn `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md`               | `AGENTS.md`/`CLAUDE.md`, kèm so sánh output trước và sau                                  |
| G2 Skill             | ✅ Cao                          | Claude Code Skills, custom slash commands, Copilot prompt files                                                | 2–3 skill hoặc slash command tự viết                                                      |
| G3 Tool Calling, MCP | ✅ Rất cao                      | Đọc/sửa file, chạy terminal, kết nối MCP server (GitHub, DB, browser)                                          | 1 MCP server tự viết (vd: đọc Notion/DB nội bộ), dùng được trong Claude Code hoặc Copilot |
| G4 Agent             | ✅ Rất cao                      | Agent mode của Copilot, Codex, Claude Code tự lên kế hoạch → sửa code → chạy test                              | Agent nhận issue → sửa code → chạy test → mở PR, có log hoặc demo                         |
| G5 Multi-agent       | ✅ Cao                          | Subagents trong Claude Code, chạy song song nhiều task trên Codex cloud                                        | Subagent chia việc (test/review/doc)                                                      |
| G6 Orchestrator      | ⚠️ Trung bình                   | Agent chính giao việc cho subagent; Copilot coding agent nhận việc từ issue                                    | Chung với G5                                                                              |
| G7 Workflow          | ✅ Cao                          | Hooks, GitHub Actions, quy trình issue → PR → review                                                           | GitHub Action tự chạy agent review PR hoặc tạo fix, có hooks kiểm tra chất lượng          |
| G8 Harness           | ✅ Rất cao                      | Bản thân Claude Code/Codex CLI chính là harness: quản lý context, quyền, sandbox, hooks                        | Bộ eval: 10–20 task mẫu, đo tỉ lệ pass, chi phí token, thời gian                          |
| G9 RAG               | ⚠️ Thấp–trung bình              | Tìm/index codebase (Copilot workspace indexing). Thường dùng grep/tìm file chứ không dùng vector RAG kinh điển | RAG trên docs nội bộ                                                                      |
