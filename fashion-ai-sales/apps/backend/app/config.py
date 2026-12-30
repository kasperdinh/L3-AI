from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Tuple

from dotenv import load_dotenv

# fashion-ai-sales/
PROJECT_ROOT = Path(__file__).resolve().parents[3]
AGENTS_DIR = PROJECT_ROOT / "agents"
SKILLS_DIR = PROJECT_ROOT / "skills"
DOCS_DIR = PROJECT_ROOT / "docs"
MCP_SERVER_SCRIPT = PROJECT_ROOT / "mcp_server" / "server.py"
DEFAULT_ENV_PATH = PROJECT_ROOT / ".env"

DEFAULT_CORS_ORIGINS: Tuple[str, ...] = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
)

load_dotenv(DEFAULT_ENV_PATH, override=False)


def _parse_bool(raw: Optional[str], default: bool = False) -> bool:
    """Parse common boolean environment variable values."""
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes"}


def _parse_optional_bool(raw: Optional[str]) -> Optional[bool]:
    """Parse an optional boolean environment variable, returning None when unset."""
    if raw is None or not raw.strip():
        return None
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    return None


def _parse_positive_int(raw: Optional[str], default: int) -> int:
    """Parse a positive integer environment variable with a safe fallback."""
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return value if value > 0 else default


def _parse_origins(raw: Optional[str]) -> Tuple[str, ...]:
    """Parse comma-separated CORS origins, falling back to safe local defaults."""
    if raw is None or not raw.strip():
        return DEFAULT_CORS_ORIGINS
    origins = tuple(origin.strip() for origin in raw.split(",") if origin.strip())
    return origins or DEFAULT_CORS_ORIGINS


@dataclass(frozen=True)
class TurnstileConfig:
    """Configuration for Cloudflare Turnstile verification and session cookies."""

    secret_key: str = ""
    session_secret: str = ""
    session_ttl_seconds: int = 3600
    cookie_secure: Optional[bool] = None
    verify_timeout_seconds: float = 6.0

    @property
    def enabled(self) -> bool:
        """Return True when server-side Turnstile verification is active."""
        return bool(self.secret_key)


@dataclass(frozen=True)
class TierConfig:
    tier: str
    provider: str  # openai_compatible | anthropic
    api_key: str
    base_url: str
    model: str
    timeout_seconds: float = 45.0
    price_per_1m_input_usd: float = 0.0
    price_per_1m_output_usd: float = 0.0


@dataclass(frozen=True)
class AppSettings:
    db_path: Path
    fast: TierConfig
    balanced: TierConfig
    agent_tiers: Dict[str, str]
    turnstile: TurnstileConfig = field(default_factory=TurnstileConfig)
    cors_origins: Tuple[str, ...] = DEFAULT_CORS_ORIGINS
    max_turns: int = 6
    max_history_messages: int = 12
    token_budget_per_run: int = 60000
    wall_clock_limit_seconds: float = 90.0
    worker_timeout_seconds: float = 45.0
    kill_switch_enabled: bool = False
    use_mcp_stdio: bool = True
    heuristic_first_routing: bool = True

    def tier_for_agent(self, agent_name: str, fallback: str = "fast") -> TierConfig:
        chosen = self.agent_tiers.get(agent_name.lower(), fallback).lower()
        return self.balanced if chosen == "balanced" else self.fast

    def pricing_map(self) -> Dict[str, Tuple[float, float]]:
        return {
            self.fast.model: (self.fast.price_per_1m_input_usd, self.fast.price_per_1m_output_usd),
            self.balanced.model: (self.balanced.price_per_1m_input_usd, self.balanced.price_per_1m_output_usd),
            "_default": (self.fast.price_per_1m_input_usd, self.fast.price_per_1m_output_usd),
        }


def _resolve_db_path(raw: Optional[str]) -> Path:
    if not raw:
        return PROJECT_ROOT / "apps" / "backend" / "data" / "sales.db"
    p = Path(raw)
    if p.is_absolute():
        return p
    return (PROJECT_ROOT / p).resolve()


def load_settings(db_path_override: Optional[Path] = None) -> AppSettings:
    """Load typed application settings from environment variables."""
    fast = TierConfig(
        tier="fast",
        provider=os.getenv("FAST_PROVIDER", "openai_compatible").strip().lower(),
        api_key=os.getenv("FAST_API_KEY", "").strip(),
        base_url=os.getenv("FAST_BASE_URL", "https://api.deepseek.com/v1").strip().rstrip("/"),
        model=os.getenv("FAST_MODEL", "deepseek-v4.1-flash-1214").strip(),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "45")),
        price_per_1m_input_usd=float(os.getenv("FAST_PRICE_PER_1M_IN", "0.27")),
        price_per_1m_output_usd=float(os.getenv("FAST_PRICE_PER_1M_OUT", "1.10")),
    )
    balanced = TierConfig(
        tier="balanced",
        provider=os.getenv("BALANCED_PROVIDER", "anthropic").strip().lower(),
        api_key=os.getenv("BALANCED_API_KEY", "").strip(),
        base_url=os.getenv("BALANCED_BASE_URL", "https://api.anthropic.com").strip().rstrip("/"),
        model=os.getenv("BALANCED_MODEL", "claude-sonnet-5-5").strip(),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "45")),
        price_per_1m_input_usd=float(os.getenv("BALANCED_PRICE_PER_1M_IN", "3.00")),
        price_per_1m_output_usd=float(os.getenv("BALANCED_PRICE_PER_1M_OUT", "15.00")),
    )
    agent_tiers = {
        "orchestrator": os.getenv("AGENT_TIER_ORCHESTRATOR", "fast").strip().lower(),
        "advisor": os.getenv("AGENT_TIER_ADVISOR", "balanced").strip().lower(),
        "policy": os.getenv("AGENT_TIER_POLICY", "fast").strip().lower(),
        "order": os.getenv("AGENT_TIER_ORDER", "fast").strip().lower(),
    }
    turnstile = TurnstileConfig(
        secret_key=os.getenv("TURNSTILE_SECRET_KEY", "").strip(),
        session_secret=os.getenv("TURNSTILE_SESSION_SECRET", "").strip(),
        session_ttl_seconds=_parse_positive_int(os.getenv("TURNSTILE_SESSION_TTL_SECONDS"), default=3600),
        cookie_secure=_parse_optional_bool(os.getenv("TURNSTILE_COOKIE_SECURE")),
    )
    return AppSettings(
        db_path=db_path_override or _resolve_db_path(os.getenv("SALES_DB_PATH")),
        fast=fast,
        balanced=balanced,
        agent_tiers=agent_tiers,
        turnstile=turnstile,
        cors_origins=_parse_origins(os.getenv("CORS_ORIGINS")),
        max_turns=int(os.getenv("AGENT_MAX_TURNS", "6")),
        max_history_messages=int(os.getenv("AGENT_MAX_HISTORY", "12")),
        token_budget_per_run=int(os.getenv("AGENT_TOKEN_BUDGET", "60000")),
        wall_clock_limit_seconds=float(os.getenv("AGENT_WALL_CLOCK_SECONDS", "90")),
        worker_timeout_seconds=float(os.getenv("AGENT_WORKER_TIMEOUT_SECONDS", "45")),
        kill_switch_enabled=_parse_bool(os.getenv("AGENT_KILL_SWITCH"), default=False),
        use_mcp_stdio=_parse_bool(os.getenv("USE_MCP_STDIO"), default=True),
        heuristic_first_routing=_parse_bool(os.getenv("HEURISTIC_FIRST_ROUTING"), default=True),
    )
