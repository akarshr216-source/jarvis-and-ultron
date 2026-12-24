"""Free-tier quota guardrail & HTTP 429 cooldown tracker."""
from __future__ import annotations

from collections import deque
import datetime as dt
import re
import threading
import time

from config import DEFAULT_COOLDOWN_SECONDS, MAX_COOLDOWN_SECONDS, MIN_REQUEST_GAP_SECONDS

RETRY_AFTER_RE = re.compile(r"retry\s*(?:in|after)\s*(\d+(?:\.\d+)?)\s*s", re.IGNORECASE)


class QuotaGuard:
    """Tracks local request cadence and enforces cooldowns after HTTP 429 responses."""

    def __init__(
        self,
        default_cooldown_seconds: int = DEFAULT_COOLDOWN_SECONDS,
        max_cooldown_seconds: int = MAX_COOLDOWN_SECONDS,
        min_request_gap_seconds: float = MIN_REQUEST_GAP_SECONDS,
    ) -> None:
        self._lock = threading.RLock()
        self._default_cooldown = max(5, default_cooldown_seconds)
        self._max_cooldown = max(self._default_cooldown, max_cooldown_seconds)
        self._min_gap = max(0.0, min_request_gap_seconds)

        self._cooldown_until: float = 0.0
        self._consecutive_429s: int = 0
        self._last_reason: str = ""
        self._last_request_monotonic: float = 0.0
        self._recent_timestamps: deque[float] = deque()
        self._day_key: str = dt.date.today().isoformat()
        self._requests_today: int = 0

    def _roll_day_unlocked(self) -> None:
        today = dt.date.today().isoformat()
        if today != self._day_key:
            self._day_key = today
            self._requests_today = 0

    def _prune_minute_unlocked(self, now: float) -> None:
        cutoff = now - 60.0
        while self._recent_timestamps and self._recent_timestamps[0] < cutoff:
            self._recent_timestamps.popleft()

    def can_send(self) -> tuple[bool, int, str]:
        """Return (allowed, wait_seconds, human_reason)."""
        now = time.monotonic()
        with self._lock:
            self._roll_day_unlocked()
            self._prune_minute_unlocked(now)
            if now < self._cooldown_until:
                wait = max(1, int(round(self._cooldown_until - now)))
                reason = self._last_reason or "Gemini free-tier quota cooldown active."
                return False, wait, f"{reason} Retry in {wait}s."
            elapsed = now - self._last_request_monotonic
            if self._last_request_monotonic > 0 and elapsed < self._min_gap:
                wait = max(1, int(round(self._min_gap - elapsed)))
                return False, wait, f"Rate pacing active. Please wait {wait}s."
            return True, 0, ""

    def record_request(self) -> None:
        now = time.monotonic()
        with self._lock:
            self._roll_day_unlocked()
            self._prune_minute_unlocked(now)
            self._recent_timestamps.append(now)
            self._last_request_monotonic = now
            self._requests_today += 1

    def record_success(self) -> None:
        with self._lock:
            self._consecutive_429s = 0
            self._last_reason = ""
            if time.monotonic() >= self._cooldown_until:
                self._cooldown_until = 0.0

    def record_rate_limit(self, error_text: str, retry_after_header: str | None = None) -> int:
        """Start or extend a cooldown window after HTTP 429 / RESOURCE_EXHAUSTED."""
        parsed_seconds: float | None = None
        if retry_after_header:
            try:
                parsed_seconds = float(retry_after_header.strip())
            except ValueError:
                parsed_seconds = None

        if parsed_seconds is None:
            match = RETRY_AFTER_RE.search(error_text or "")
            if match:
                try:
                    parsed_seconds = float(match.group(1))
                except ValueError:
                    parsed_seconds = None

        with self._lock:
            self._consecutive_429s += 1
            if parsed_seconds is not None and parsed_seconds > 0:
                cooldown = int(min(self._max_cooldown, max(5, round(parsed_seconds))))
            else:
                backoff = self._default_cooldown * (2 ** min(self._consecutive_429s - 1, 3))
                cooldown = int(min(self._max_cooldown, backoff))
            self._cooldown_until = time.monotonic() + cooldown
            self._last_reason = "Free-tier quota reached (HTTP 429)."
            return cooldown

    def clear_cooldown(self) -> None:
        with self._lock:
            self._cooldown_until = 0.0
            self._consecutive_429s = 0
            self._last_reason = ""

    def stats(self) -> dict[str, int | str]:
        now = time.monotonic()
        with self._lock:
            self._roll_day_unlocked()
            self._prune_minute_unlocked(now)
            remaining = max(0, int(round(self._cooldown_until - now))) if now < self._cooldown_until else 0
            return {
                "cooldown_remaining_seconds": remaining,
                "requests_last_minute": len(self._recent_timestamps),
                "requests_today": self._requests_today,
                "last_reason": self._last_reason,
            }
