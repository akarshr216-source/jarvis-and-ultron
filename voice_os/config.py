"""Central configuration constants for Voice OS (Windows desktop)."""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "Voice OS"
APP_DIR = Path(__file__).resolve().parent
AGENTS_FILE = Path(os.environ.get("VOICE_OS_AGENTS_FILE", str(APP_DIR / "agents.json")))
STATE_FILE = APP_DIR / "runtime_state.json"

# Gemini AI Studio free-tier-friendly model defaults.
# Verify availability against your Google AI Studio account quota dashboard
# before heavy use, as Google periodically adjusts free-tier RPM/RPD caps.
DEFAULT_FLASH_MODEL = "gemini-helium"
DEFAULT_FLASH_LITE_MODEL = "gemini-3.5-flash-lite"
DEFAULT_LIVE_MODEL = "gemini-4-live"
DEFAULT_TTS_MODEL = "gemini-3.8-flash-lite-tts"

ALLOWED_FREE_TIER_MODELS = (
    DEFAULT_FLASH_MODEL,
    DEFAULT_FLASH_LITE_MODEL,
    "gemini-4-hydrogen",
    DEFAULT_LIVE_MODEL,
)

# Dictation constants
DEFAULT_DICTATION_HOTKEY = "ctrl+alt+d"
DEFAULT_WHISPER_MODEL = os.environ.get("VOICE_OS_WHISPER_MODEL", "tiny.en")
DICTATION_SAMPLE_RATE = 16000
DICTATION_CHANNELS = 1
MAX_DICTATION_SECONDS = 60

# On-demand screenshot limits (tuned for a 2020 Lenovo IdeaPad + free quota)
SCREENSHOT_MAX_WIDTH = 1280
SCREENSHOT_JPEG_QUALITY = 78

# Status orb semantic colors (matches spec)
COLOR_DICTATION = "#16A34A"  # Green = Dictation
COLOR_COOLDOWN = "#D97706"   # Amber = Fallback / Cooldown
COLOR_IDLE_FALLBACK = "#64748B"

# Quota / HTTP 429 cooldown defaults
DEFAULT_COOLDOWN_SECONDS = 45
MAX_COOLDOWN_SECONDS = 300
MIN_REQUEST_GAP_SECONDS = 1.0

# Optional localhost-only FastAPI bridge (never bind 0.0.0.0)
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = int(os.environ.get("VOICE_OS_BRIDGE_PORT", "8765"))

# Privacy notice required for Google AI Studio Free Tier
FREE_TIER_PRIVACY_NOTICE = (
    "Google AI Studio Free Tier Notice: Prompts, audio, and on-demand screenshots "
    "sent with a free-tier GEMINI_API_KEY may be reviewed by humans and used by "
    "Google to improve its products under Google's unpaid-tier API terms. "
    "Do not capture passwords, banking tabs, private messages, or confidential code. "
    "Switch to a billing-enabled key or keep sensitive text in local dictation only."
)


def get_gemini_api_key() -> str:
    """Read Gemini API key strictly from environment variables (never hardcoded)."""
    return (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )


def get_openwhispr_bridge_path() -> Path:
    """Default local bridge metadata file written by the OpenWhispr desktop app."""
    return Path.home() / ".openwhispr" / "cli-bridge.json"
