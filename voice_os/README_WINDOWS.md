# Voice OS — Native Windows Desktop (`E:\voice_os\`)

A frameless, always-on-top multi-agent Windows Voice OS powered by the Google AI Studio **free tier** (`google-genai`) and an **OpenWhispr-first** dictation pipeline.

## Honest Verification & Platform Status

| Component | Status | Notes |
| --- | --- | --- |
| `agents.json`, `models.py`, `agent_manager.py`, `quota_guard.py`, `cleanup_punctuation_local` | **Verified** (Python 3.11 syntax & unit tests pass) | Tested in Linux container with `unittest` |
| `gemini_client.py`, `screen_capture.py`, `injector.py`, `tts_player.py`, `hotkeys.py`, `bridge_server.py`, `app.py`, `ui/*.py` | **Syntax-checked only — UNTESTED on Windows** | Requires Windows 10/11 desktop, mic, display, and `GEMINI_API_KEY` |
| **OpenWhispr** dictation integration | **Unverified against your local install** | PyPI has **no** official `openwhisper` package. The real open-source tool is **OpenWhispr** (`github.com/OpenWhispr/openwhispr`, CLI `@openwhispr/cli`). |
| **Python 3.15** compatibility | **Partial / Caution** | `PyQt6` may work, but `faster-whisper` depends on `ctranslate2`, which frequently lacks prebuilt Windows wheels on brand-new Python major versions. **Python 3.12** is recommended if you use `faster-whisper`. |
| **PyInstaller** single-file EXE | **Not tested / Known limits** | Bundling `pygame`, `PyQt6`, `edge-tts`, `mss`, and `ctranslate2` requires `--collect-all` flags and produces a large binary (150–600 MB). Run via `.venv\Scripts\python.exe app.py` or a startup shortcut first. |

## Project Layout (`E:\voice_os\`)

```text
E:\voice_os\
├── app.py                     # Main PyQt6 entry point + FastAPI daemon thread
├── config.py                  # Env-only API keys, free-tier model constants, privacy notice
├── models.py                  # Validated dataclasses (AgentConfig, DictationResult, RuntimeSnapshot)
├── agent_manager.py           # Thread-safe CRUD + atomic JSON writes + import/export
├── quota_guard.py             # HTTP 429 / RESOURCE_EXHAUSTED cooldown + RPM/RPD counters
├── gemini_client.py           # google-genai Interactions API wrapper + on-demand vision
├── screen_capture.py          # Single-frame mss + Pillow resize (max 1280px JPEG)
├── injector.py                # Windows clipboard + Ctrl+V paste injection
├── tts_player.py              # edge-tts neural voices + pyttsx3 offline SAPI5 fallback
├── hotkeys.py                 # Dynamic global Windows hotkeys loaded from agents.json
├── bridge_server.py           # Optional localhost-only FastAPI bridge (127.0.0.1:8765)
├── agents.json                # Starter registry: JARVIS, ULTRON, ARC LUNA - LUNASIGHT
├── dictation/
│   └── openwhisper_backend.py # OpenWhispr CLI -> faster-whisper -> SpeechRecognition
├── ui/
│   ├── orb_overlay.py         # Frameless always-on-top draggable orb
│   ├── agent_dialog.py        # Add / Edit / Duplicate / Delete / Import / Export dialog
│   └── tray.py                # System tray icon, switcher, toggles, reload, exit
├── tests/
│   └── test_core.py           # Pure-Python unit tests
├── requirements.txt
├── setup_windows.bat
└── run_windows.bat
```

## Windows Command Prompt (`cmd`) Install & Run

1. Unzip the bundle to `E:\voice_os\`.
2. Open **Command Prompt (`cmd`)** and run:

```cmd
cd /d E:\voice_os
setup_windows.bat
```

3. *(Optional, for OpenWhispr primary dictation)* Install OpenWhispr desktop app from `https://github.com/OpenWhispr/openwhispr` and install the CLI bridge:

```cmd
npm install -g @openwhispr/cli
openwhispr doctor
```

4. Set your Google AI Studio **free-tier** API key in the environment (never hardcode it in files):

```cmd
set GEMINI_API_KEY=YOUR_KEY_HERE
```

To persist it for your Windows user account (open a new `cmd` window afterward):

```cmd
setx GEMINI_API_KEY "YOUR_KEY_HERE"
```

5. Launch Voice OS:

```cmd
run_windows.bat
```

## Verification Commands (`cmd`)

```cmd
cd /d E:\voice_os
.venv\Scripts\python.exe -m py_compile app.py config.py models.py agent_manager.py quota_guard.py gemini_client.py screen_capture.py injector.py tts_player.py hotkeys.py bridge_server.py dictation\openwhisper_backend.py ui\orb_overlay.py ui\agent_dialog.py ui\tray.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -c "from dictation.openwhisper_backend import DictationPipeline; print('Dictation backend:', DictationPipeline().active_backend_name)"
curl http://127.0.0.1:8765/health
curl http://127.0.0.1:8765/status
```

## Free-Tier Privacy Notice

Under Google AI Studio's **unpaid/free tier**, prompts, audio, and on-demand screenshots sent with `GEMINI_API_KEY` may be reviewed by humans and used to improve Google products. Avoid capturing passwords, banking screens, private messages, or proprietary source code. Local dictation (OpenWhispr / faster-whisper) stays on-device.

## Default Hotkeys & Orb Colors

- **Blue (`#2563EB`) — `Ctrl+Alt+J`**: JARVIS (Education Tutor)
- **Red (`#DC2626`) — `Ctrl+Alt+U`**: ULTRON (Coding Engineer)
- **Violet (`#7C3AED`) — `Ctrl+Alt+L`**: ARC LUNA - LUNASIGHT (Visual & Spatial Helper)
- **Green (`#16A34A`) — `Ctrl+Alt+D`**: Dictation (push-to-talk toggle)
- **Amber (`#D97706`)**: Fallback dictation backend active or HTTP 429 cooldown
- **Click orb**: Prompt active agent · **Shift+Click orb**: Include on-demand screenshot · **Double-click orb**: Toggle dictation

## Packaging Note (PyInstaller)

PyInstaller is optional and **not tested** here. If you attempt it later on Windows with Python 3.12:

```cmd
.venv\Scripts\pip.exe install pyinstaller
.venv\Scripts\pyinstaller.exe --noconfirm --windowed --name VoiceOS --add-data "agents.json;." app.py
```

Running directly from `.venv\Scripts\pythonw.exe E:\voice_os\app.py` via a Windows Startup folder shortcut (`shell:startup`) is smaller, faster to update, and avoids antivirus false positives.
