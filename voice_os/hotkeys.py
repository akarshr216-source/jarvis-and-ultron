"""Dynamic global Windows hotkey manager driven straight from agents.json."""
from __future__ import annotations

from typing import Callable

from agent_manager import AgentManager


class HotkeyManager:
    """Registers agent hotkeys + dictation hotkey dynamically with zero hardcoding."""

    def __init__(
        self,
        agent_manager: AgentManager,
        on_agent_hotkey: Callable[[str], None],
        on_dictation_hotkey: Callable[[], None],
    ) -> None:
        self.agent_manager = agent_manager
        self.on_agent_hotkey = on_agent_hotkey
        self.on_dictation_hotkey = on_dictation_hotkey
        self._registered_handles: list = []
        self.last_errors: list[str] = []

    def register_all(self) -> list[str]:
        self.unregister_all()
        self.last_errors = []
        try:
            import keyboard  # type: ignore
        except ImportError:
            msg = "Global hotkeys require the 'keyboard' package: pip install keyboard"
            self.last_errors.append(msg)
            return self.last_errors

        dict_hk = self.agent_manager.dictation_hotkey
        if dict_hk:
            try:
                handle = keyboard.add_hotkey(dict_hk, self.on_dictation_hotkey)
                self._registered_handles.append(handle)
            except Exception as exc:
                self.last_errors.append(f"Dictation hotkey '{dict_hk}' failed: {exc}")

        for agent in self.agent_manager.list_agents():
            if not agent.hotkey:
                continue
            aid = agent.id
            try:
                handle = keyboard.add_hotkey(
                    agent.hotkey,
                    lambda target_id=aid: self.on_agent_hotkey(target_id),
                )
                self._registered_handles.append(handle)
            except Exception as exc:
                self.last_errors.append(
                    f"Agent '{agent.name}' hotkey '{agent.hotkey}' failed: {exc}"
                )
        return self.last_errors

    def unregister_all(self) -> None:
        if not self._registered_handles:
            return
        try:
            import keyboard  # type: ignore

            for handle in self._registered_handles:
                try:
                    keyboard.remove_hotkey(handle)
                except Exception:
                    pass
        except ImportError:
            pass
        self._registered_handles = []
