"""Threaded TTS playback using edge-tts neural voices with pyttsx3 offline fallback."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
import queue
import tempfile
import threading


class TTSPlayer:
    """Non-blocking spoken response queue supporting mute and stop."""

    def __init__(self) -> None:
        self.muted: bool = False
        self._queue: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._run, name="voice-os-tts", daemon=True)
        self._worker.start()

    def speak(self, text: str, voice_preset: str = "en-US-AriaNeural") -> None:
        clean = (text or "").strip()
        if not clean or self.muted:
            return
        self._queue.put((clean, voice_preset))

    def stop_all(self) -> None:
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        try:
            import pygame  # type: ignore

            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass

    def shutdown(self) -> None:
        self._stop_event.set()
        self.stop_all()
        self._queue.put(None)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            item = self._queue.get()
            if item is None:
                break
            text, voice = item
            if self.muted:
                continue
            if not self._try_edge_tts(text, voice):
                self._try_pyttsx3(text)

    def _try_edge_tts(self, text: str, voice: str) -> bool:
        mp3_path: Path | None = None
        try:
            import edge_tts  # type: ignore
            import pygame  # type: ignore

            fd, name = tempfile.mkstemp(prefix="voice_os_tts_", suffix=".mp3")
            os.close(fd)
            mp3_path = Path(name)

            async def _synthesize() -> None:
                comm = edge_tts.Communicate(text, voice)
                await comm.save(str(mp3_path))

            asyncio.run(_synthesize())

            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(str(mp3_path))
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy() and not self._stop_event.is_set():
                if self.muted:
                    pygame.mixer.music.stop()
                    break
                threading.Event().wait(0.08)
            pygame.mixer.music.unload()
            return True
        except Exception:
            return False
        finally:
            if mp3_path and mp3_path.exists():
                try:
                    mp3_path.unlink()
                except OSError:
                    pass

    @staticmethod
    def _try_pyttsx3(text: str) -> None:
        try:
            import pyttsx3  # type: ignore

            engine = pyttsx3.init()
            engine.setProperty("rate", 175)
            engine.say(text)
            engine.runAndWait()
        except Exception:
            # Silent fail if no Windows audio output or SAPI5 voice is available.
            pass
