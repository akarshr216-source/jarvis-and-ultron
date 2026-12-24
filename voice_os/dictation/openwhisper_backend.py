"""OpenWhispr-first dictation pipeline with explicit local fallbacks.

Honesty / package verification note:
- PyPI does NOT ship an official "openwhisper" package.
- The real open-source desktop dictation project is **OpenWhispr**
  (https://github.com/OpenWhispr/openwhispr), which exposes a local CLI bridge
  via `@openwhispr/cli` (`openwhispr --local transcribe <audio.wav> --format json`)
  and writes metadata to `~/.openwhispr/cli-bridge.json`.
- Backend priority order:
  1. `openwhispr_local`  — local OpenWhispr CLI / desktop bridge
  2. `faster_whisper`    — local `faster-whisper` (tiny.en / base.en, int8 CPU)
  3. `windows_sapi`      — `SpeechRecognition` Sphinx/Windows fallback
- On Python 3.15 Windows, `ctranslate2` (required by `faster-whisper`) may lack
  prebuilt wheels; Python 3.12 is recommended if installing faster-whisper.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
import wave

from config import (
    DEFAULT_WHISPER_MODEL,
    DICTATION_CHANNELS,
    DICTATION_SAMPLE_RATE,
    MAX_DICTATION_SECONDS,
    get_openwhispr_bridge_path,
)
from models import DictationResult


def cleanup_punctuation_local(text: str) -> str:
    """Lightweight offline punctuation & spacing cleanup (no network/API cost)."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return ""
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = cleaned[0].upper() + cleaned[1:]
    if cleaned[-1] not in ".!?":
        cleaned += "."
    return cleaned


class PushToTalkRecorder:
    """Records 16 kHz mono PCM WAV from the active Windows microphone."""

    def __init__(
        self,
        sample_rate: int = DICTATION_SAMPLE_RATE,
        channels: int = DICTATION_CHANNELS,
        max_seconds: int = MAX_DICTATION_SECONDS,
    ) -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self.max_seconds = max_seconds
        self._stream = None
        self._frames: list[bytes] = []
        self._recording = False
        self._started_at = 0.0
        self._lock = threading.Lock()

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    def start(self) -> None:
        with self._lock:
            if self._recording:
                return
            try:
                import sounddevice as sd  # type: ignore
            except ImportError as exc:
                raise RuntimeError(
                    "Microphone recording requires sounddevice. Run: pip install sounddevice"
                ) from exc

            self._frames = []
            self._started_at = time.monotonic()

            def _callback(indata, frames, time_info, status) -> None:
                if status:
                    pass
                with self._lock:
                    if not self._recording:
                        return
                    if time.monotonic() - self._started_at > self.max_seconds:
                        return
                    self._frames.append(bytes(indata))

            self._recording = True
            try:
                self._stream = sd.RawInputStream(
                    samplerate=self.sample_rate,
                    channels=self.channels,
                    dtype="int16",
                    callback=_callback,
                )
                self._stream.start()
            except Exception as exc:
                self._recording = False
                self._stream = None
                raise RuntimeError(
                    f"Failed to open microphone stream: {exc}. "
                    "Check Windows Settings > Privacy > Microphone."
                ) from exc

    def stop_to_wav(self) -> tuple[Path, float]:
        with self._lock:
            if not self._recording:
                raise RuntimeError("Recorder is not active.")
            self._recording = False
            stream = self._stream
            self._stream = None
            frames = list(self._frames)
            duration = max(0.0, time.monotonic() - self._started_at)

        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

        if not frames:
            raise RuntimeError("No audio captured. Confirm your microphone is unmuted.")

        fd, path_str = tempfile.mkstemp(prefix="voice_os_ptt_", suffix=".wav")
        os.close(fd)
        wav_path = Path(path_str)
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)  # int16
            wf.setframerate(self.sample_rate)
            wf.writeframes(b"".join(frames))
        return wav_path, duration


class DictationPipeline:
    """Routes WAV dictation through OpenWhispr first, with explicit fallback warnings."""

    def __init__(self, whisper_model_size: str = DEFAULT_WHISPER_MODEL) -> None:
        self.whisper_model_size = whisper_model_size
        self._faster_whisper_model = None
        self.active_backend_name = self.detect_backend()

    def _openwhispr_available(self) -> bool:
        cli = shutil.which("openwhispr")
        bridge = get_openwhispr_bridge_path()
        return bool(cli) and bridge.exists()

    def _faster_whisper_available(self) -> bool:
        try:
            import faster_whisper  # type: ignore  # noqa: F401

            return True
        except ImportError:
            return False

    def _speech_recognition_available(self) -> bool:
        try:
            import speech_recognition  # type: ignore  # noqa: F401

            return True
        except ImportError:
            return False

    def detect_backend(self) -> str:
        if self._openwhispr_available():
            return "openwhispr_local"
        if self._faster_whisper_available():
            return f"faster_whisper ({self.whisper_model_size})"
        if self._speech_recognition_available():
            return "speech_recognition_fallback"
        return "none_installed"

    def transcribe_file(
        self,
        wav_path: Path,
        duration_seconds: float = 0.0,
        cleanup: bool = True,
    ) -> DictationResult:
        # 1) Primary: Local OpenWhispr CLI / desktop bridge
        if self._openwhispr_available():
            result = self._run_openwhispr(wav_path, duration_seconds)
            if not result.error:
                self.active_backend_name = result.backend
                if cleanup:
                    result.text = cleanup_punctuation_local(result.text)
                return result
            openwhispr_err = result.error
        else:
            openwhispr_err = (
                "OpenWhispr CLI ('openwhispr') or ~/.openwhispr/cli-bridge.json not found."
            )

        # 2) Fallback: local faster-whisper (tiny.en / base.en int8 CPU)
        if self._faster_whisper_available():
            result = self._run_faster_whisper(wav_path, duration_seconds)
            if not result.error:
                self.active_backend_name = result.backend
                result.used_fallback = True
                result.warning = f"Fallback active (OpenWhispr unavailable: {openwhispr_err})"
                if cleanup:
                    result.text = cleanup_punctuation_local(result.text)
                return result
            fw_err = result.error
        else:
            fw_err = "faster-whisper is not installed (note: Python 3.15 may lack ctranslate2 wheels)."

        # 3) Last-resort fallback: SpeechRecognition offline/Windows helper
        if self._speech_recognition_available():
            result = self._run_speech_recognition(wav_path, duration_seconds)
            if not result.error:
                self.active_backend_name = result.backend
                result.used_fallback = True
                result.warning = (
                    f"Fallback active (OpenWhispr: {openwhispr_err} | faster-whisper: {fw_err})"
                )
                if cleanup:
                    result.text = cleanup_punctuation_local(result.text)
                return result
            sr_err = result.error
        else:
            sr_err = "SpeechRecognition package is not installed."

        self.active_backend_name = "none_installed"
        return DictationResult(
            text="",
            backend="none",
            used_fallback=True,
            duration_seconds=duration_seconds,
            error=(
                "No dictation backend succeeded.\n"
                f"1. OpenWhispr: {openwhispr_err}\n"
                f"2. faster-whisper: {fw_err}\n"
                f"3. SpeechRecognition: {sr_err}"
            ),
        )

    def _run_openwhispr(self, wav_path: Path, duration: float) -> DictationResult:
        try:
            proc = subprocess.run(
                ["openwhispr", "--local", "transcribe", str(wav_path), "--format", "json"],
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            if proc.returncode != 0:
                return DictationResult(
                    text="",
                    backend="openwhispr_local",
                    used_fallback=False,
                    duration_seconds=duration,
                    error=(proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip(),
                )
            data = json.loads(proc.stdout)
            text = (
                data.get("text")
                or data.get("transcript")
                or data.get("transcription", {}).get("text", "")
                or ""
            ).strip()
            return DictationResult(
                text=text,
                backend="openwhispr_local",
                used_fallback=False,
                duration_seconds=duration,
            )
        except Exception as exc:
            return DictationResult(
                text="",
                backend="openwhispr_local",
                used_fallback=False,
                duration_seconds=duration,
                error=str(exc),
            )

    def _run_faster_whisper(self, wav_path: Path, duration: float) -> DictationResult:
        try:
            from faster_whisper import WhisperModel  # type: ignore

            if self._faster_whisper_model is None:
                # int8 CPU keeps a 2020 Lenovo IdeaPad responsive without CUDA.
                self._faster_whisper_model = WhisperModel(
                    self.whisper_model_size,
                    device="cpu",
                    compute_type="int8",
                )
            segments, _info = self._faster_whisper_model.transcribe(
                str(wav_path),
                beam_size=1,
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            return DictationResult(
                text=text,
                backend=f"faster_whisper ({self.whisper_model_size})",
                used_fallback=True,
                duration_seconds=duration,
            )
        except Exception as exc:
            return DictationResult(
                text="",
                backend="faster_whisper",
                used_fallback=True,
                duration_seconds=duration,
                error=f"{exc}",
            )

    def _run_speech_recognition(self, wav_path: Path, duration: float) -> DictationResult:
        try:
            import speech_recognition as sr  # type: ignore

            recognizer = sr.Recognizer()
            with sr.AudioFile(str(wav_path)) as source:
                audio = recognizer.record(source)
            # Uses PocketSphinx if installed locally; raises RequestError/UnknownValueError otherwise.
            if hasattr(recognizer, "recognize_sphinx"):
                text = recognizer.recognize_sphinx(audio).strip()
            else:
                text = ""
            if not text:
                return DictationResult(
                    text="",
                    backend="speech_recognition_fallback",
                    used_fallback=True,
                    duration_seconds=duration,
                    error="No offline recognizer returned text.",
                )
            return DictationResult(
                text=text,
                backend="speech_recognition_fallback",
                used_fallback=True,
                duration_seconds=duration,
            )
        except Exception as exc:
            return DictationResult(
                text="",
                backend="speech_recognition_fallback",
                used_fallback=True,
                duration_seconds=duration,
                error=str(exc),
            )
