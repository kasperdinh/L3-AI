from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.config import AGENTS_DIR, SKILLS_DIR

ALLOWED_RESOURCE_DIRS = ("references", "assets")
_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def compute_template_hash(text: str) -> str:
    """Return short deterministic SHA-256 digest for prompt template auditing."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def render_strict(
    template: str,
    variables: Dict[str, Any],
    *,
    escape_xml: bool = True,
) -> str:
    """Strictly render {var} placeholders; raises ValueError if any variable is missing."""
    required = list(dict.fromkeys(_PLACEHOLDER_RE.findall(template)))
    missing = [name for name in required if name not in variables or variables[name] is None]
    if missing:
        raise ValueError(f"Thiếu biến template bắt buộc: {', '.join(missing)}")

    def _replace(match: re.Match) -> str:
        raw = str(variables[match.group(1)])
        return html.escape(raw, quote=False) if escape_xml else raw

    return _PLACEHOLDER_RE.sub(_replace, template)


def wrap_user_query(query: str) -> str:
    """Safely isolate untrusted user input inside <user_query> with XML escaping."""
    return render_strict("<user_query>\n{query}\n</user_query>", {"query": query}, escape_xml=True)


@dataclass(frozen=True)
class AgentDefinition:
    name: str
    tier: str
    description: str
    tools: List[str]
    instructions: str
    path: Path
    template_id: str = ""
    version: str = "1.0.0"
    content_hash: str = ""


@dataclass(frozen=True)
class SkillMetadata:
    name: str
    description: str
    triggers: List[str]
    path: Path
    always: bool = False
    model_invoked: bool = True
    user_invoked: bool = True
    owner: str = ""
    version: str = "1.0.0"
    status: str = "active"
    deprecated_at: Optional[str] = None
    changelog: str = ""
    references: List[str] = field(default_factory=list)
    assets: List[str] = field(default_factory=list)
    scripts: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class LoadedSkill:
    metadata: SkillMetadata
    body: str


def _parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    stripped = text.lstrip()
    if not stripped.startswith("---"):
        return {}, text.strip()
    parts = stripped.split("---", 2)
    if len(parts) < 3:
        return {}, text.strip()
    raw_meta, body = parts[1], parts[2].strip()
    meta: Dict[str, str] = {}
    for line in raw_meta.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, v = s.split(":", 1)
        meta[k.strip().lower()] = v.strip()
    return meta, body


def _split_csv(raw: str) -> List[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_bool(raw: Optional[str], default: bool) -> bool:
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in ("true", "1", "yes")


def _list_subdir_files(skill_dir: Path, subdir: str) -> List[str]:
    target = skill_dir / subdir
    if not target.exists() or not target.is_dir():
        return []
    return sorted(
        f"{subdir}/{p.relative_to(target).as_posix()}"
        for p in target.rglob("*")
        if p.is_file()
    )


class FileLoader:
    """Loads AGENT.md definitions and implements 3-tier progressive disclosure for SKILL.md."""

    def __init__(self, agents_dir: Path = AGENTS_DIR, skills_dir: Path = SKILLS_DIR) -> None:
        self.agents_dir = agents_dir
        self.skills_dir = skills_dir
        self._agent_cache: Dict[str, AgentDefinition] = {}
        self._skill_meta_cache: Optional[List[SkillMetadata]] = None
        self._skill_body_cache: Dict[str, LoadedSkill] = {}

    def load_agent(self, name: str) -> AgentDefinition:
        key = name.lower()
        if key in self._agent_cache:
            return self._agent_cache[key]
        path = self.agents_dir / key / "AGENT.md"
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy định nghĩa agent: {path}")
        meta, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
        name_val = meta.get("name", key)
        defn = AgentDefinition(
            name=name_val,
            tier=meta.get("tier", "fast"),
            description=meta.get("description", ""),
            tools=_split_csv(meta.get("tools", "")),
            instructions=body,
            path=path,
            template_id=meta.get("template_id", name_val),
            version=meta.get("version", "1.0.0").strip('"').strip("'"),
            content_hash=compute_template_hash(body),
        )
        self._agent_cache[key] = defn
        return defn

    def list_skill_metadata(self) -> List[SkillMetadata]:
        """Tier-1 loading: metadata only (name, description, flags, resource filenames)."""
        if self._skill_meta_cache is not None:
            return self._skill_meta_cache
        items: List[SkillMetadata] = []
        if self.skills_dir.exists():
            for skill_file in sorted(self.skills_dir.glob("*/SKILL.md")):
                skill_dir = skill_file.parent
                meta, _ = _parse_frontmatter(skill_file.read_text(encoding="utf-8"))
                is_always = _parse_bool(meta.get("always"), False)
                items.append(
                    SkillMetadata(
                        name=meta.get("name", skill_dir.name),
                        description=meta.get("description", ""),
                        triggers=[t.lower() for t in _split_csv(meta.get("triggers", ""))],
                        path=skill_file,
                        always=is_always,
                        model_invoked=_parse_bool(meta.get("model_invoked"), not is_always),
                        user_invoked=_parse_bool(meta.get("user_invoked"), not is_always),
                        owner=meta.get("owner", ""),
                        version=meta.get("version", "1.0.0").strip('"').strip("'"),
                        status=meta.get("status", "active").strip('"').strip("'"),
                        deprecated_at=(
                            None
                            if meta.get("deprecated_at", "null").strip().lower() in ("", "null", "none")
                            else meta.get("deprecated_at", "").strip()
                        ),
                        changelog=meta.get("changelog", "").strip('"').strip("'"),
                        references=_list_subdir_files(skill_dir, "references"),
                        assets=_list_subdir_files(skill_dir, "assets"),
                        scripts=_list_subdir_files(skill_dir, "scripts"),
                    )
                )
        self._skill_meta_cache = items
        return items

    def list_always_skills(self) -> List[SkillMetadata]:
        return [m for m in self.list_skill_metadata() if m.always]

    def list_model_invocable_skills(self) -> List[SkillMetadata]:
        return [m for m in self.list_skill_metadata() if m.model_invoked and not m.always]

    def list_user_invocable_skills(self) -> List[SkillMetadata]:
        return [m for m in self.list_skill_metadata() if m.user_invoked]

    def render_skill_catalog(self) -> str:
        """Render compact Tier-1 <available_skills> catalog for model-invoked progressive disclosure."""
        invocable = self.list_model_invocable_skills()
        if not invocable:
            return ""
        lines = [
            "<available_skills>",
            "Khi yêu cầu khớp mô tả của một skill bên dưới, hãy gọi load_skill(name) song song với các tool tra cứu ở lượt đầu. "
            "Không gọi skill cho các yêu cầu ngoài phạm vi mô tả.",
        ]
        for meta in invocable:
            res_list = meta.references + meta.assets
            res_note = f" resources={','.join(res_list)}" if res_list else ""
            lines.append(f'- {meta.name}: {meta.description}{res_note}')
        lines.append("</available_skills>")
        return "\n".join(lines)

    def parse_slash_command(self, query: str) -> Tuple[Optional[str], str]:
        """Parse leading user-invoked slash command like '/size-advisor 1m72 68kg'."""
        stripped = query.strip()
        match = re.match(r"^/([a-z0-9-]+)(?:\s+(.*))?$", stripped, flags=re.IGNORECASE | re.DOTALL)
        if not match:
            return None, query
        skill_name = match.group(1).lower()
        remainder = (match.group(2) or "").strip()
        allowed = {m.name.lower() for m in self.list_user_invocable_skills()}
        if skill_name not in allowed:
            return None, query
        return skill_name, remainder or f"Áp dụng hướng dẫn của skill {skill_name}."

    def match_skills(self, query: str) -> List[SkillMetadata]:
        """Legacy keyword trigger matcher (kept for offline trigger eval comparison)."""
        low = query.lower()
        matched: List[SkillMetadata] = []
        for meta in self.list_skill_metadata():
            if meta.always:
                continue
            if any(trigger in low for trigger in meta.triggers):
                matched.append(meta)
        return matched

    def load_skill(self, name: str) -> LoadedSkill:
        """Tier-2 loading: read full SKILL.md body only when invoked."""
        if name in self._skill_body_cache:
            return self._skill_body_cache[name]
        meta = next((m for m in self.list_skill_metadata() if m.name == name), None)
        if not meta:
            raise FileNotFoundError(f"Không tìm thấy skill '{name}'.")
        _, body = _parse_frontmatter(meta.path.read_text(encoding="utf-8"))
        loaded = LoadedSkill(metadata=meta, body=body)
        self._skill_body_cache[name] = loaded
        return loaded

    def read_skill_resource(self, skill_name: str, rel_path: str) -> str:
        """Tier-3 loading: safely read a file inside references/ or assets/ (blocks path traversal)."""
        meta = next((m for m in self.list_skill_metadata() if m.name == skill_name), None)
        if not meta:
            raise FileNotFoundError(f"Không tìm thấy skill '{skill_name}'.")

        normalized = rel_path.strip().replace("\\", "/")
        if normalized.startswith("/") or ".." in normalized.split("/"):
            raise PermissionError("Đường dẫn tài nguyên không hợp lệ.")
        top_dir = normalized.split("/", 1)[0]
        if top_dir not in ALLOWED_RESOURCE_DIRS:
            raise PermissionError(f"Chỉ được đọc tài nguyên trong {ALLOWED_RESOURCE_DIRS}.")

        skill_root = meta.path.parent.resolve()
        target = (skill_root / normalized).resolve()
        if not str(target).startswith(str(skill_root) + "/") or not target.is_file():
            raise FileNotFoundError(f"Không tìm thấy tài nguyên '{normalized}' trong skill '{skill_name}'.")

        return target.read_text(encoding="utf-8")

    def load_always_skills(self) -> List[LoadedSkill]:
        return [self.load_skill(m.name) for m in self.list_always_skills()]

    def load_triggered_skills(self, query: str) -> List[LoadedSkill]:
        return [self.load_skill(m.name) for m in self.match_skills(query)]
