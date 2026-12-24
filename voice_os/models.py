"""Typed data models and validation helpers for Voice OS."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any, Literal

OrbMode = Literal["idle", "listening", "thinking", "speaking", "dictation", "cooldown", "fallback"]

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")
HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


@dataclass
class AgentConfig:
    """Single data-driven agent record loaded from agents.json."""

    id: str
    name: str
    domain: str
    system_prompt: str
    accent_color: str = "#2563EB"
    voice_preset: str = "en-US-AriaNeural"
    hotkey: str = ""
    gemini_free_model: str = "gemini-helium"
    vision_on_demand: bool = True
    dictation_enabled: bool = True
    grounding_enabled: bool = False

    def validate(self) -> None:
        if not ID_PATTERN.match(self.id):
            raise ValueError(
                f"Invalid agent id '{self.id}'. Use lowercase letters, digits, hyphens, or underscores (2-63 chars)."
            )
        if not self.name.strip():
            raise ValueError("Agent name cannot be empty.")
        if not self.domain.strip():
            raise ValueError("Agent domain cannot be empty.")
        if not self.system_prompt.strip():
            raise ValueError("Agent system_prompt cannot be empty.")
        if not HEX_COLOR_PATTERN.match(self.accent_color):
            raise ValueError(f"Invalid accent_color '{self.accent_color}'. Expected #RRGGBB.")
        if not self.gemini_free_model.strip():
            raise ValueError("gemini_free_model cannot be empty.")
        if not self.voice_preset.strip():
            raise ValueError("voice_preset cannot be empty.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AgentConfig":
        agent = cls(
            id=str(raw.get("id", "")).strip().lower(),
            name=str(raw.get("name", "")).strip(),
            domain=str(raw.get("domain", "")).strip(),
            system_prompt=str(raw.get("system_prompt", "")).strip(),
            accent_color=str(raw.get("accent_color", "#2563EB")).strip(),
            voice_preset=str(raw.get("voice_preset", "en-US-AriaNeural")).strip(),
            hotkey=str(raw.get("hotkey", "")).strip().lower(),
            gemini_free_model=str(raw.get("gemini_free_model", "gemini-helium")).strip(),
            vision_on_demand=bool(raw.get("vision_on_demand", True)),
            dictation_enabled=bool(raw.get("dictation_enabled", True)),
            grounding_enabled=bool(raw.get("grounding_enabled", False)),
        )
        agent.validate()
        return agent


@dataclass
class AgentRegistryDocument:
    """Top-level structure of E:\\voice_os\\agents.json."""

    schema_version: int = 1
    default_agent_id: str = ""
    dictation_hotkey: str = "ctrl+alt+d"
    agents: list[AgentConfig] = field(default_factory=list)


@dataclass
class DictationResult:
    """Result returned by the OpenWhisper/fallback dictation pipeline."""

    text: str
    backend: str
    used_fallback: bool
    warning: str = ""
    duration_seconds: float = 0.0
    error: str = ""


@dataclass
class RuntimeSnapshot:
    """Serializable status snapshot for the overlay, tray, and FastAPI bridge."""

    mode: OrbMode = "idle"
    active_agent_id: str = ""
    active_agent_name: str = ""
    status_text: str = "Ready"
    accent_color: str = "#2563EB"
    cooldown_remaining_seconds: int = 0
    dictation_backend: str = "uninitialized"
    last_error: str = ""
    vision_enabled: bool = True
    tts_muted: bool = False
    requests_last_minute: int = 0
    requests_today: int = 0
