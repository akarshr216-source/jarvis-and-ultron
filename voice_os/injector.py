"""Clipboard and direct paste injection into whichever Windows app has focus."""
from __future__ import annotations

import time


def inject_text_into_active_window(
    text: str,
    restore_clipboard: bool = True,
    paste_delay_seconds: float = 0.08,
) -> None:
    """Copy text to Windows clipboard and emit Ctrl+V into the focused window.

    Uses pyperclip + keyboard. Restores the prior clipboard text after a short
    delay so the user's copied content isn't permanently clobbered.
    """
    payload = (text or "").strip()
    if not payload:
        return

    try:
        import pyperclip  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Clipboard injection requires pyperclip. Run: pip install pyperclip") from exc

    previous_clipboard: str | None = None
    if restore_clipboard:
        try:
            previous_clipboard = pyperclip.paste()
        except Exception:
            previous_clipboard = None

    pyperclip.copy(payload)
    time.sleep(paste_delay_seconds)

    try:
        import keyboard  # type: ignore

        keyboard.send("ctrl+v")
    except Exception as exc:
        # Fallback: text remains safely on the clipboard for manual Ctrl+V.
        raise RuntimeError(
            f"Copied to clipboard, but automatic Ctrl+V failed ({exc}). "
            "Some elevated/admin Windows apps require running Voice OS as Administrator."
        ) from exc

    if restore_clipboard and previous_clipboard is not None:
        time.sleep(0.25)
        try:
            pyperclip.copy(previous_clipboard)
        except Exception:
            pass
