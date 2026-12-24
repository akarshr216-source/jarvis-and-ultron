"""Data-driven multi-agent registry manager backed by agents.json.

No agent names or behaviors are hardcoded here; every agent is loaded from JSON
and supports Add, Edit, Duplicate, Delete, Import, Export, and live reload.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from typing import Callable

from config import AGENTS_FILE, DEFAULT_DICTATION_HOTKEY
from models import AgentConfig


class AgentRegistryError(RuntimeError):
    """Raised when loading, validating, or persisting agents.json fails."""


class AgentManager:
    """Thread-safe CRUD manager for E:\\voice_os\\agents.json."""

    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = Path(file_path) if file_path else AGENTS_FILE
        self._lock = threading.RLock()
        self._agents: dict[str, AgentConfig] = {}
        self._default_agent_id: str = ""
        self._dictation_hotkey: str = DEFAULT_DICTATION_HOTKEY
        self._listeners: list[Callable[[], None]] = []
        self.load()

    def on_change(self, callback: Callable[[], None]) -> None:
        """Register a listener notified after any save or reload."""
        with self._lock:
            self._listeners.append(callback)

    def _notify(self) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb()
            except Exception:
                # UI/hotkey callbacks must not break persistence.
                pass

    def load(self) -> None:
        with self._lock:
            if not self.file_path.exists():
                raise AgentRegistryError(f"Registry file not found: {self.file_path}")
            try:
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise AgentRegistryError(f"Invalid JSON in {self.file_path}: {exc}") from exc

            parsed = self._parse_document(raw)
            self._agents = {agent.id: agent for agent in parsed["agents"]}
            self._default_agent_id = parsed["default_agent_id"]
            self._dictation_hotkey = parsed["dictation_hotkey"]
        self._notify()

    def reload(self) -> list[AgentConfig]:
        self.load()
        return self.list_agents()

    @staticmethod
    def _parse_document(raw: dict) -> dict:
        if not isinstance(raw, dict):
            raise AgentRegistryError("agents.json root must be a JSON object.")
        raw_agents = raw.get("agents")
        if not isinstance(raw_agents, list) or len(raw_agents) == 0:
            raise AgentRegistryError("agents.json must contain a non-empty 'agents' list.")

        agents: list[AgentConfig] = []
        seen_ids: set[str] = set()
        seen_hotkeys: dict[str, str] = {}
        dictation_hotkey = str(raw.get("dictation_hotkey", DEFAULT_DICTATION_HOTKEY)).strip().lower()
        if dictation_hotkey:
            seen_hotkeys[dictation_hotkey] = "__dictation__"

        for entry in raw_agents:
            if not isinstance(entry, dict):
                raise AgentRegistryError("Each item in 'agents' must be a JSON object.")
            agent = AgentConfig.from_dict(entry)
            if agent.id in seen_ids:
                raise AgentRegistryError(f"Duplicate agent id detected: '{agent.id}'.")
            if agent.hotkey:
                owner = seen_hotkeys.get(agent.hotkey)
                if owner is not None:
                    raise AgentRegistryError(
                        f"Hotkey conflict on '{agent.hotkey}' between '{owner}' and '{agent.id}'."
                    )
                seen_hotkeys[agent.hotkey] = agent.id
            seen_ids.add(agent.id)
            agents.append(agent)

        default_id = str(raw.get("default_agent_id", "")).strip().lower()
        if default_id not in seen_ids:
            default_id = agents[0].id

        return {
            "agents": agents,
            "default_agent_id": default_id,
            "dictation_hotkey": dictation_hotkey or DEFAULT_DICTATION_HOTKEY,
        }

    def _serialize_unlocked(self) -> dict:
        return {
            "schema_version": 1,
            "default_agent_id": self._default_agent_id,
            "dictation_hotkey": self._dictation_hotkey,
            "agents": [agent.to_dict() for agent in self._agents.values()],
        }

    def _save_unlocked(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._serialize_unlocked(), indent=2, ensure_ascii=False) + "\n"

        # Backup previous valid registry before atomic overwrite.
        if self.file_path.exists():
            backup_path = self.file_path.with_suffix(".json.bak")
            shutil.copy2(self.file_path, backup_path)

        fd, tmp_name = tempfile.mkstemp(
            prefix=".agents_",
            suffix=".tmp",
            dir=str(self.file_path.parent),
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.file_path)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    @property
    def dictation_hotkey(self) -> str:
        with self._lock:
            return self._dictation_hotkey

    @property
    def default_agent_id(self) -> str:
        with self._lock:
            return self._default_agent_id

    def list_agents(self) -> list[AgentConfig]:
        with self._lock:
            return [copy.deepcopy(a) for a in self._agents.values()]

    def get_agent(self, agent_id: str) -> AgentConfig | None:
        with self._lock:
            agent = self._agents.get(agent_id.strip().lower())
            return copy.deepcopy(agent) if agent else None

    def get_default_agent(self) -> AgentConfig:
        with self._lock:
            if self._default_agent_id in self._agents:
                return copy.deepcopy(self._agents[self._default_agent_id])
            return copy.deepcopy(next(iter(self._agents.values())))

    def _ensure_unique_hotkey_unlocked(self, hotkey: str, exclude_id: str | None = None) -> None:
        if not hotkey:
            return
        hk = hotkey.lower()
        if hk == self._dictation_hotkey.lower():
            raise AgentRegistryError(f"Hotkey '{hotkey}' is reserved for Dictation.")
        for aid, existing in self._agents.items():
            if exclude_id and aid == exclude_id:
                continue
            if existing.hotkey and existing.hotkey.lower() == hk:
                raise AgentRegistryError(
                    f"Hotkey '{hotkey}' is already assigned to agent '{existing.name}' ({aid})."
                )

    def add_agent(self, agent: AgentConfig) -> AgentConfig:
        agent.id = agent.id.strip().lower()
        agent.hotkey = agent.hotkey.strip().lower()
        agent.validate()
        with self._lock:
            if agent.id in self._agents:
                raise AgentRegistryError(f"Agent id '{agent.id}' already exists.")
            self._ensure_unique_hotkey_unlocked(agent.hotkey)
            self._agents[agent.id] = copy.deepcopy(agent)
            self._save_unlocked()
        self._notify()
        return copy.deepcopy(agent)

    def update_agent(self, original_id: str, updated: AgentConfig) -> AgentConfig:
        old_id = original_id.strip().lower()
        updated.id = updated.id.strip().lower()
        updated.hotkey = updated.hotkey.strip().lower()
        updated.validate()
        with self._lock:
            if old_id not in self._agents:
                raise AgentRegistryError(f"Agent '{old_id}' does not exist.")
            if updated.id != old_id and updated.id in self._agents:
                raise AgentRegistryError(f"Cannot rename to '{updated.id}': id already exists.")
            self._ensure_unique_hotkey_unlocked(updated.hotkey, exclude_id=old_id)
            if updated.id != old_id:
                # Preserve dict insertion order by rebuilding.
                rebuilt: dict[str, AgentConfig] = {}
                for k, v in self._agents.items():
                    if k == old_id:
                        rebuilt[updated.id] = copy.deepcopy(updated)
                    else:
                        rebuilt[k] = v
                self._agents = rebuilt
                if self._default_agent_id == old_id:
                    self._default_agent_id = updated.id
            else:
                self._agents[old_id] = copy.deepcopy(updated)
            self._save_unlocked()
        self._notify()
        return copy.deepcopy(updated)

    def duplicate_agent(self, source_id: str) -> AgentConfig:
        src_key = source_id.strip().lower()
        with self._lock:
            source = self._agents.get(src_key)
            if not source:
                raise AgentRegistryError(f"Agent '{src_key}' does not exist.")
            counter = 2
            while f"{src_key}-copy-{counter}" in self._agents:
                counter += 1
            new_id = f"{src_key}-copy-{counter}"
            clone = copy.deepcopy(source)
            clone.id = new_id
            clone.name = f"{source.name} Copy {counter}"
            clone.hotkey = ""  # Avoid hotkey collision with source agent.
            clone.validate()
            self._agents[new_id] = clone
            self._save_unlocked()
        self._notify()
        return copy.deepcopy(clone)

    def delete_agent(self, agent_id: str) -> None:
        key = agent_id.strip().lower()
        with self._lock:
            if key not in self._agents:
                raise AgentRegistryError(f"Agent '{key}' does not exist.")
            if len(self._agents) <= 1:
                raise AgentRegistryError("Cannot delete the last remaining agent.")
            del self._agents[key]
            if self._default_agent_id == key:
                self._default_agent_id = next(iter(self._agents.keys()))
            self._save_unlocked()
        self._notify()

    def set_default_agent(self, agent_id: str) -> None:
        key = agent_id.strip().lower()
        with self._lock:
            if key not in self._agents:
                raise AgentRegistryError(f"Agent '{key}' does not exist.")
            self._default_agent_id = key
            self._save_unlocked()
        self._notify()

    def export_json(self, destination: Path) -> Path:
        with self._lock:
            data = json.dumps(self._serialize_unlocked(), indent=2, ensure_ascii=False) + "\n"
        dest = Path(destination)
        dest.write_text(data, encoding="utf-8")
        return dest

    def import_json(self, source: Path, merge: bool = False) -> list[AgentConfig]:
        src = Path(source)
        try:
            raw = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AgentRegistryError(f"Failed to read import file {src}: {exc}") from exc

        parsed = self._parse_document(raw)
        with self._lock:
            if merge:
                for agent in parsed["agents"]:
                    hotkey = agent.hotkey
                    if hotkey:
                        try:
                            self._ensure_unique_hotkey_unlocked(hotkey, exclude_id=agent.id)
                        except AgentRegistryError:
                            agent.hotkey = ""
                    self._agents[agent.id] = copy.deepcopy(agent)
            else:
                self._agents = {a.id: copy.deepcopy(a) for a in parsed["agents"]}
                self._default_agent_id = parsed["default_agent_id"]
                self._dictation_hotkey = parsed["dictation_hotkey"]
            self._save_unlocked()
        self._notify()
        return self.list_agents()
