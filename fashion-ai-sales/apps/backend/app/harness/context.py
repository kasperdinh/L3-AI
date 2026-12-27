from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from app.harness.hooks import redact_secrets
from app.llm.types import LLMMessage

_THINKING_RE = re.compile(r"<thinking>(.*?)</thinking>", flags=re.DOTALL | re.IGNORECASE)
_ANSWER_RE = re.compile(r"<answer>(.*?)</answer>", flags=re.DOTALL | re.IGNORECASE)


def extract_tagged_answer(text: str) -> Tuple[str, Optional[str]]:
    """Extract optional <thinking> trace and return only customer-facing <answer> content."""
    thinking_match = _THINKING_RE.search(text)
    answer_match = _ANSWER_RE.search(text)
    thinking = thinking_match.group(1).strip() if thinking_match else None
    if answer_match:
        return answer_match.group(1).strip(), thinking
    if thinking_match:
        stripped = _THINKING_RE.sub("", text).strip()
        return stripped, thinking
    return text.strip(), None


def auto_compact_messages(
    messages: List[LLMMessage],
    max_chars: int = 12000,
) -> Tuple[List[LLMMessage], bool, int, int]:
    """Auto-compact older messages when context exceeds max_chars without splitting tool_use/tool pairs."""
    before = sum(len(m.content or "") for m in messages)
    if before <= max_chars or len(messages) <= 2:
        return messages, False, before, before

    # Always keep the trailing active block (tool results + their assistant tool_calls + latest user turn)
    cut = len(messages) - 1
    while cut > 0 and messages[cut].role == "tool":
        cut -= 1
    if cut > 0 and messages[cut].role == "assistant" and messages[cut].tool_calls:
        cut -= 1
    if cut <= 0:
        # Single huge active turn: truncate older bulky tool payloads in place while preserving tool_call_id
        trimmed_msgs: List[LLMMessage] = []
        for idx, m in enumerate(messages):
            if m.role == "tool" and len(m.content or "") > 1600 and idx < len(messages) - 1:
                trimmed_msgs.append(
                    LLMMessage(
                        role="tool",
                        tool_call_id=m.tool_call_id,
                        tool_name=m.tool_name,
                        content=(m.content or "")[:1600] + "\n...[đã rút gọn ngữ cảnh]",
                    )
                )
            else:
                trimmed_msgs.append(m)
        after = sum(len(m.content or "") for m in trimmed_msgs)
        return trimmed_msgs, after < before, before, after

    older = messages[:cut]
    kept = messages[cut:]
    summary_lines = []
    for m in older[-6:]:
        snippet = (m.content or "").replace("\n", " ").strip()[:140]
        if snippet:
            summary_lines.append(f"- {m.role}: {snippet}")
    compact_msg = LLMMessage(
        role="user",
        content="[Tóm tắt ngữ cảnh cũ để giữ trong giới hạn]\n" + "\n".join(summary_lines),
    )
    compacted = [compact_msg] + kept
    after = sum(len(m.content or "") for m in compacted)
    if after >= before:
        return messages, False, before, before
    return compacted, True, before, after


def compact_history_for_budget(history: List[LLMMessage], max_chars: int = 3600) -> List[LLMMessage]:
    """Keep recent turns intact and compact older messages when approaching context budget (G4 A05 / AG 05)."""
    total_chars = sum(len(m.content or "") for m in history)
    if total_chars <= max_chars or len(history) <= 4:
        return list(history)
    kept = list(history[-4:])
    older = history[:-4]
    summary_lines = [f"- {m.role}: {(m.content or '').strip()[:120]}" for m in older[-4:]]
    compact_note = LLMMessage(
        role="user",
        content="[Tóm tắt hội thoại trước để tiết kiệm ngữ cảnh]\n" + "\n".join(summary_lines),
    )
    return [compact_note] + kept


def clean_customer_reply(text: str) -> str:
    """Strip secrets, raw markdown syntax, and accidental internal file/folder paths from customer-facing text."""
    out = str(redact_secrets(text))
    # Remove parenthetical file/folder citations like "(docs/return-warranty-policy.md)" or "(`docs/`)"
    out = re.sub(r"\s*\(\s*`?(?:docs|agents|skills|mcp_server|apps)/[^)\n]*`?\s*\)", "", out)
    # Remove inline backticks containing internal paths
    out = re.sub(r"`(?:docs|agents|skills|mcp_server|apps)/[^`\n]*`", "thông tin cửa hàng", out)
    out = re.sub(r"\b(?:docs|agents|skills|mcp_server|apps)/[\w./-]*\.md\b", "thông tin cửa hàng", out)
    out = re.sub(r"\b(?:docs|agents|skills|mcp_server|apps)/", "thông tin cửa hàng", out)
    # Convert markdown links [label](url) -> label
    out = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", out)
    # Strip markdown bold/italic/code/heading markers
    out = re.sub(r"\*\*([^*]+)\*\*", r"\1", out)
    out = re.sub(r"__([^_]+)__", r"\1", out)
    out = re.sub(r"`([^`]+)`", r"\1", out)
    out = re.sub(r"^#{1,6}\s+", "", out, flags=re.MULTILINE)
    # Collapse leftover duplicate spaces & excessive blank lines
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def compact_tool_result_for_llm(tool_name: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Shrink bulky catalog SKU arrays before appending to LLM history (UI cards keep full payload)."""

    def _compact_product(p: Dict[str, Any]) -> Dict[str, Any]:
        skus = p.get("skus") or []
        in_stock = [
            f"{s['sku_id']} ({s['size']}/{s['color']}, kho:{s['stock']})"
            for s in skus
            if isinstance(s, dict) and int(s.get("stock", 0)) > 0
        ]
        out_of_stock = [
            f"{s['size']}/{s['color']}"
            for s in skus
            if isinstance(s, dict) and int(s.get("stock", 0)) <= 0
        ]
        compact: Dict[str, Any] = {
            "product_id": p.get("product_id"),
            "name": p.get("name"),
            "category": p.get("category"),
            "gender": p.get("gender"),
            "fit": p.get("fit"),
            "fabric": p.get("fabric"),
            "features": p.get("features"),
            "price_vnd": p.get("price_vnd"),
            "in_stock_skus": in_stock,
        }
        if out_of_stock:
            compact["out_of_stock"] = out_of_stock
        if p.get("description"):
            compact["description"] = p["description"]
        if p.get("care_note"):
            compact["care_note"] = p["care_note"]
        return compact

    if tool_name == "search_catalog" and isinstance(data.get("items"), list):
        return {
            "total": data.get("total", len(data["items"])),
            "items": [_compact_product(item) for item in data["items"] if isinstance(item, dict)],
        }
    if tool_name == "get_product_detail" and data.get("product_id"):
        return _compact_product(data)
    return data
