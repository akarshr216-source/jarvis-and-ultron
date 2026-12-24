"""Main entry point for Voice OS (native Windows desktop PyQt6 application).

Run on Windows Command Prompt (cmd):
  E:\\voice_os\\.venv\\Scripts\\python.exe E:\\voice_os\\app.py
"""
from __future__ import annotations

import os
import sys
import threading
from typing import Any

from agent_manager import AgentManager, AgentRegistryError
from bridge_server import build_bridge_app
from config import (
    APP_NAME,
    BRIDGE_HOST,
    BRIDGE_PORT,
    COLOR_COOLDOWN,
    COLOR_DICTATION,
    FREE_TIER_PRIVACY_NOTICE,
    get_gemini_api_key,
)
from dictation.openwhisper_backend import DictationPipeline, PushToTalkRecorder
from gemini_client import GeminiBrain
from hotkeys import HotkeyManager
from injector import inject_text_into_active_window
from models import RuntimeSnapshot
from quota_guard import QuotaGuard
from screen_capture import capture_screen_on_demand
from tts_player import TTSPlayer


class VoiceOSController:
    """Coordinates PyQt6 overlay, tray, hotkeys, OpenWhispr dictation, and Gemini free tier."""

    def __init__(self, qt_app: Any) -> None:
        from PyQt6.QtCore import QObject, pyqtSignal
        from PyQt6.QtWidgets import QMessageBox

        from ui.agent_dialog import AgentRegistryDialog
        from ui.orb_overlay import FloatingOrbOverlay, PromptPopupDialog
        from ui.tray import VoiceOSTray

        self.qt_app = qt_app
        self._PromptPopupDialog = PromptPopupDialog
        self._QMessageBox = QMessageBox
        self._AgentRegistryDialog = AgentRegistryDialog

        class _SignalBus(QObject):
            state_changed = pyqtSignal()
            agent_requested = pyqtSignal(str)
            dictation_requested = pyqtSignal()
            notify_message = pyqtSignal(str, str)

        self.signals = _SignalBus()
        self.signals.state_changed.connect(self._sync_ui)
        self.signals.agent_requested.connect(self.select_and_invoke_agent)
        self.signals.dictation_requested.connect(self.toggle_dictation)
        self.signals.notify_message.connect(self._show_tray_notification)

        self.agent_manager = AgentManager()
        self.quota_guard = QuotaGuard()
        self.gemini = GeminiBrain(self.quota_guard)
        self.dictation = DictationPipeline()
        self.recorder = PushToTalkRecorder()
        self.tts = TTSPlayer()

        self.active_agent = self.agent_manager.get_default_agent()
        self.vision_enabled = True
        self.cleanup_enabled = True
        self.snapshot = RuntimeSnapshot(
            mode="idle",
            active_agent_id=self.active_agent.id,
            active_agent_name=self.active_agent.name,
            status_text="Ready",
            accent_color=self.active_agent.accent_color,
            dictation_backend=self.dictation.active_backend_name,
        )

        self.overlay = FloatingOrbOverlay()
        self.overlay.move_to_top_center(margin_top=16)
        self.overlay.clicked.connect(lambda with_screen: self.prompt_active_agent(with_screen))
        self.overlay.double_clicked.connect(self.toggle_dictation)
        self.overlay.show()

        self.tray = VoiceOSTray(
            self.agent_manager,
            on_switch_agent=self.switch_agent,
            on_toggle_dictation=self.toggle_dictation,
            on_manage_agents=self.open_agent_manager,
            on_reload_config=self.reload_config,
            on_toggle_vision=self._set_vision_enabled,
            on_toggle_mute=self._set_tts_muted,
            on_toggle_cleanup=self._set_cleanup_enabled,
            on_show_privacy=self.show_privacy_dialog,
            on_toggle_overlay=self._toggle_overlay,
            on_exit=self.shutdown,
        )
        self.tray.show()

        self.hotkeys = HotkeyManager(
            self.agent_manager,
            on_agent_hotkey=lambda aid: self.signals.agent_requested.emit(aid),
            on_dictation_hotkey=lambda: self.signals.dictation_requested.emit(),
        )
        self.agent_manager.on_change(self._on_registry_changed)
        self._register_hotkeys()
        self._sync_ui()

        if os.environ.get("VOICE_OS_DISABLE_BRIDGE", "0") != "1":
            self._start_bridge_thread()

        if not get_gemini_api_key():
            self.signals.notify_message.emit(
                APP_NAME,
                "GEMINI_API_KEY is not set. Set it in cmd before invoking Gemini agents.",
            )

    def _register_hotkeys(self) -> None:
        errors = self.hotkeys.register_all()
        if errors:
            self.snapshot.last_error = errors[0]
            self.signals.notify_message.emit("Hotkey Warning", errors[0])

    def _on_registry_changed(self) -> None:
        current = self.agent_manager.get_agent(self.active_agent.id)
        self.active_agent = current or self.agent_manager.get_default_agent()
        self._register_hotkeys()
        self.tray.rebuild_menu(self.active_agent.id)
        self.signals.state_changed.emit()

    def _sync_ui(self) -> None:
        stats = self.quota_guard.stats()
        cooldown = int(stats["cooldown_remaining_seconds"])
        mode = "cooldown" if cooldown > 0 and self.snapshot.mode == "idle" else self.snapshot.mode
        color = self.snapshot.accent_color
        if mode == "dictation":
            color = COLOR_DICTATION
        elif mode in ("cooldown", "fallback"):
            color = COLOR_COOLDOWN

        self.overlay.set_state(
            label="DICTATION" if mode == "dictation" else self.active_agent.name,
            sublabel=self.snapshot.status_text,
            mode=mode,
            accent_hex=color,
            cooldown_seconds=cooldown,
        )
        self.tray.set_accent(
            color,
            f"{APP_NAME} · {self.active_agent.name} · {self.snapshot.status_text}",
        )

    def _show_tray_notification(self, title: str, message: str) -> None:
        self.tray.showMessage(title, message, timeout=4000)

    def _set_vision_enabled(self, enabled: bool) -> None:
        self.vision_enabled = enabled
        self.snapshot.vision_enabled = enabled

    def _set_tts_muted(self, muted: bool) -> None:
        self.tts.muted = muted
        if muted:
            self.tts.stop_all()
        self.snapshot.tts_muted = muted

    def _set_cleanup_enabled(self, enabled: bool) -> None:
        self.cleanup_enabled = enabled

    def _toggle_overlay(self) -> None:
        if self.overlay.isVisible():
            self.overlay.hide()
        else:
            self.overlay.show()

    def show_privacy_dialog(self) -> None:
        self._QMessageBox.information(None, "Google AI Studio Free-Tier Privacy", FREE_TIER_PRIVACY_NOTICE)

    def open_agent_manager(self) -> None:
        dlg = self._AgentRegistryDialog(self.agent_manager)
        dlg.exec()

    def reload_config(self) -> None:
        try:
            self.agent_manager.reload()
            self.signals.notify_message.emit(APP_NAME, "Reloaded agents.json.")
        except AgentRegistryError as exc:
            self._QMessageBox.warning(None, "Reload Failed", str(exc))

    def switch_agent(self, agent_id: str) -> None:
        agent = self.agent_manager.get_agent(agent_id)
        if not agent:
            return
        self.active_agent = agent
        self.snapshot.mode = "idle"
        self.snapshot.active_agent_id = agent.id
        self.snapshot.active_agent_name = agent.name
        self.snapshot.accent_color = agent.accent_color
        self.snapshot.status_text = "Ready"
        self.tray.rebuild_menu(agent.id)
        self.signals.state_changed.emit()

    def select_and_invoke_agent(self, agent_id: str) -> None:
        self.switch_agent(agent_id)
        self.prompt_active_agent(with_screenshot=False)

    def prompt_active_agent(self, with_screenshot: bool = False) -> None:
        text, ok = self._PromptPopupDialog.ask(
            agent_name=self.active_agent.name,
            agent_domain=self.active_agent.domain,
            accent_hex=self.active_agent.accent_color,
            with_screenshot=with_screenshot,
            anchor_widget=self.overlay,
        )
        if not ok or not text.strip():
            return
        threading.Thread(
            target=self._run_invoke_worker,
            args=(self.active_agent.id, text.strip(), with_screenshot),
            daemon=True,
        ).start()

    def _run_invoke_worker(self, agent_id: str, prompt: str, capture_screen: bool) -> dict[str, Any]:
        agent = self.agent_manager.get_agent(agent_id)
        if not agent:
            return {"ok": False, "error": f"Unknown agent '{agent_id}'."}

        self.snapshot.mode = "thinking"
        self.snapshot.accent_color = agent.accent_color
        self.snapshot.status_text = "Capturing screen..." if capture_screen else "Thinking..."
        self.signals.state_changed.emit()

        img_bytes: bytes | None = None
        img_mime = "image/jpeg"
        if capture_screen and self.vision_enabled and agent.vision_on_demand:
            try:
                img_bytes, img_mime = capture_screen_on_demand()
            except Exception as exc:
                self.snapshot.last_error = str(exc)
                self.signals.notify_message.emit("Screen Capture Failed", str(exc))

        res = self.gemini.ask(agent, prompt, image_bytes=img_bytes, image_mime=img_mime)
        if res.error:
            self.snapshot.mode = "cooldown" if res.cooldown_seconds > 0 else "fallback"
            self.snapshot.status_text = (
                f"Cooldown {res.cooldown_seconds}s" if res.cooldown_seconds > 0 else "Error"
            )
            self.snapshot.last_error = res.error
            self.signals.notify_message.emit(agent.name, res.error)
            self.signals.state_changed.emit()
            return {"ok": False, "error": res.error, "cooldown_seconds": res.cooldown_seconds}

        self.snapshot.mode = "speaking"
        self.snapshot.accent_color = agent.accent_color
        self.snapshot.status_text = "Speaking..."
        self.signals.state_changed.emit()

        self.tts.speak(res.text, agent.voice_preset)
        self.signals.notify_message.emit(agent.name, res.text[:220])

        self.snapshot.mode = "idle"
        self.snapshot.status_text = "Ready"
        self.signals.state_changed.emit()
        return {"ok": True, "agent_id": agent.id, "model": res.model, "reply": res.text}

    def toggle_dictation(self) -> None:
        if not self.recorder.is_recording:
            try:
                self.recorder.start()
                self.snapshot.mode = "dictation"
                self.snapshot.accent_color = COLOR_DICTATION
                self.snapshot.status_text = "Listening... (hotkey stops)"
                self.signals.state_changed.emit()
            except Exception as exc:
                self.snapshot.mode = "fallback"
                self.snapshot.status_text = "Mic error"
                self.snapshot.last_error = str(exc)
                self.signals.notify_message.emit("Dictation Error", str(exc))
                self.signals.state_changed.emit()
            return

        # Stop & transcribe on worker thread so PyQt6 stays responsive
        threading.Thread(target=self._finish_dictation_worker, daemon=True).start()

    def _finish_dictation_worker(self) -> None:
        wav_path = None
        try:
            self.snapshot.mode = "dictation"
            self.snapshot.status_text = "Transcribing..."
            self.signals.state_changed.emit()

            wav_path, duration = self.recorder.stop_to_wav()
            result = self.dictation.transcribe_file(
                wav_path,
                duration_seconds=duration,
                cleanup=self.cleanup_enabled,
            )
            self.snapshot.dictation_backend = result.backend

            if result.error:
                self.snapshot.mode = "fallback"
                self.snapshot.status_text = "Setup needed"
                self.snapshot.last_error = result.error
                self.signals.notify_message.emit("Dictation Setup Error", result.error[:240])
                self.signals.state_changed.emit()
                return

            if result.warning:
                self.snapshot.mode = "fallback"
                self.snapshot.status_text = "Fallback active"
                self.signals.notify_message.emit("Dictation Fallback", result.warning[:220])
            else:
                self.snapshot.mode = "idle"
                self.snapshot.status_text = "Injected text"

            if result.text:
                inject_text_into_active_window(result.text)
            self.signals.state_changed.emit()
        except Exception as exc:
            self.snapshot.mode = "fallback"
            self.snapshot.status_text = "Dictation error"
            self.snapshot.last_error = str(exc)
            self.signals.notify_message.emit("Dictation Error", str(exc))
            self.signals.state_changed.emit()
        finally:
            if wav_path and wav_path.exists():
                try:
                    wav_path.unlink()
                except OSError:
                    pass

    def _get_status_dict(self) -> dict[str, Any]:
        stats = self.quota_guard.stats()
        return {
            "mode": self.snapshot.mode,
            "active_agent_id": self.active_agent.id,
            "active_agent_name": self.active_agent.name,
            "status_text": self.snapshot.status_text,
            "accent_color": self.snapshot.accent_color,
            "cooldown_remaining_seconds": stats["cooldown_remaining_seconds"],
            "dictation_backend": self.dictation.active_backend_name,
            "last_error": self.snapshot.last_error,
            "vision_enabled": self.vision_enabled,
            "tts_muted": self.tts.muted,
            "requests_last_minute": stats["requests_last_minute"],
            "requests_today": stats["requests_today"],
        }

    def _start_bridge_thread(self) -> None:
        def _serve() -> None:
            try:
                import uvicorn  # type: ignore

                app = build_bridge_app(
                    self.agent_manager,
                    self.quota_guard,
                    self._get_status_dict,
                    self._run_invoke_worker,
                    lambda: self.agent_manager.reload(),
                )
                uvicorn.run(app, host=BRIDGE_HOST, port=BRIDGE_PORT, log_level="warning")
            except Exception as exc:
                self.snapshot.last_error = f"Bridge unavailable: {exc}"

        threading.Thread(target=_serve, name="voice-os-bridge", daemon=True).start()

    def shutdown(self) -> None:
        self.hotkeys.unregister_all()
        self.tts.shutdown()
        self.tray.hide()
        self.overlay.close()
        self.qt_app.quit()


def main() -> int:
    try:
        from PyQt6.QtWidgets import QApplication
    except ImportError as exc:
        print(
            "PyQt6 is not installed. Run: pip install PyQt6\n"
            f"Details: {exc}",
            file=sys.stderr,
        )
        return 1

    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    _controller = VoiceOSController(qt_app)
    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
