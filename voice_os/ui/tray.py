"""Windows System Tray controller built directly from agents.json."""
from __future__ import annotations

from typing import Callable

from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from agent_manager import AgentManager


def _make_icon(hex_color: str) -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(QColor(hex_color))
    painter.setPen(QColor("#FFFFFF"))
    painter.drawEllipse(3, 3, 26, 26)
    painter.end()
    return QIcon(pixmap)


class VoiceOSTray(QSystemTrayIcon):
    """System tray icon with dynamic agent switcher, quick toggles, and clean exit."""

    def __init__(
        self,
        agent_manager: AgentManager,
        *,
        on_switch_agent: Callable[[str], None],
        on_toggle_dictation: Callable[[], None],
        on_manage_agents: Callable[[], None],
        on_reload_config: Callable[[], None],
        on_toggle_vision: Callable[[bool], None],
        on_toggle_mute: Callable[[bool], None],
        on_toggle_cleanup: Callable[[bool], None],
        on_show_privacy: Callable[[], None],
        on_toggle_overlay: Callable[[], None],
        on_exit: Callable[[], None],
    ) -> None:
        super().__init__(_make_icon("#2563EB"))
        self.agent_manager = agent_manager
        self._callbacks = {
            "switch": on_switch_agent,
            "dictate": on_toggle_dictation,
            "manage": on_manage_agents,
            "reload": on_reload_config,
            "vision": on_toggle_vision,
            "mute": on_toggle_mute,
            "cleanup": on_toggle_cleanup,
            "privacy": on_show_privacy,
            "overlay": on_toggle_overlay,
            "exit": on_exit,
        }
        self._vision_enabled = True
        self._tts_muted = False
        self._cleanup_enabled = True

        self.menu = QMenu()
        self.setContextMenu(self.menu)
        self.setToolTip("Voice OS — Windows Desktop Assistant")
        self.rebuild_menu(active_agent_id=agent_manager.default_agent_id)

    def set_accent(self, hex_color: str, tooltip: str) -> None:
        self.setIcon(_make_icon(hex_color))
        self.setToolTip(tooltip)

    def rebuild_menu(self, active_agent_id: str) -> None:
        self.menu.clear()

        switch_menu = self.menu.addMenu("Switch Agent")
        for agent in self.agent_manager.list_agents():
            label = f"{agent.name} ({agent.domain})"
            if agent.hotkey:
                label += f"  [{agent.hotkey}]"
            action = QAction(label, self.menu)
            action.setCheckable(True)
            action.setChecked(agent.id == active_agent_id)
            aid = agent.id
            action.triggered.connect(lambda _checked=False, target=aid: self._callbacks["switch"](target))
            switch_menu.addAction(action)

        dict_action = self.menu.addAction(
            f"Toggle Dictation [{self.agent_manager.dictation_hotkey}]"
        )
        dict_action.triggered.connect(self._callbacks["dictate"])

        self.menu.addSeparator()

        vis_action = QAction("Vision on Demand", self.menu)
        vis_action.setCheckable(True)
        vis_action.setChecked(self._vision_enabled)
        vis_action.triggered.connect(self._handle_vision)
        self.menu.addAction(vis_action)

        mute_action = QAction("Mute Spoken Replies", self.menu)
        mute_action.setCheckable(True)
        mute_action.setChecked(self._tts_muted)
        mute_action.triggered.connect(self._handle_mute)
        self.menu.addAction(mute_action)

        clean_action = QAction("Cleanup Dictation Punctuation", self.menu)
        clean_action.setCheckable(True)
        clean_action.setChecked(self._cleanup_enabled)
        clean_action.triggered.connect(self._handle_cleanup)
        self.menu.addAction(clean_action)

        self.menu.addSeparator()
        self.menu.addAction("Show / Hide Floating Orb").triggered.connect(self._callbacks["overlay"])
        self.menu.addAction("Manage Agents (agents.json)...").triggered.connect(self._callbacks["manage"])
        self.menu.addAction("Reload Config").triggered.connect(self._callbacks["reload"])
        self.menu.addAction("Free-Tier Privacy Notice...").triggered.connect(self._callbacks["privacy"])
        self.menu.addSeparator()
        self.menu.addAction("Exit Voice OS").triggered.connect(self._callbacks["exit"])

    def _handle_vision(self, checked: bool) -> None:
        self._vision_enabled = checked
        self._callbacks["vision"](checked)

    def _handle_mute(self, checked: bool) -> None:
        self._tts_muted = checked
        self._callbacks["mute"](checked)

    def _handle_cleanup(self, checked: bool) -> None:
        self._cleanup_enabled = checked
        self._callbacks["cleanup"](checked)
