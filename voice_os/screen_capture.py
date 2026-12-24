"""On-demand screenshot capture tuned for low CPU and free-tier token budgets.

Never performs continuous video streaming; captures exactly one frame only when
explicitly invoked by the user (e.g. Shift+Click orb or /invoke with capture_screen=true).
"""
from __future__ import annotations

import io
from config import SCREENSHOT_JPEG_QUALITY, SCREENSHOT_MAX_WIDTH


def capture_screen_on_demand(
    max_width: int = SCREENSHOT_MAX_WIDTH,
    jpeg_quality: int = SCREENSHOT_JPEG_QUALITY,
) -> tuple[bytes, str]:
    """Capture the primary monitor and return (jpeg_bytes, 'image/jpeg')."""
    try:
        import mss  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Screen capture requires mss and Pillow. Run: pip install mss pillow"
        ) from exc

    with mss.mss() as sct:
        # Monitor index 1 is the primary display; 0 is all monitors stitched together.
        monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
        raw = sct.grab(monitor)
        image = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    if image.width > max_width:
        ratio = max_width / float(image.width)
        target_height = max(1, int(round(image.height * ratio)))
        image = image.resize((max_width, target_height), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=jpeg_quality, optimize=True)
    return buffer.getvalue(), "image/jpeg"
