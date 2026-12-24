"""Gemini AI Studio free-tier client wrapper using the official google-genai SDK.

API key is read exclusively from GEMINI_API_KEY / GOOGLE_API_KEY environment variables.
All agent prompts, models, and tool flags come directly from AgentConfig (agents.json).
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

from config import get_gemini_api_key
from models import AgentConfig
from quota_guard import QuotaGuard


@dataclass
class GeminiResponse:
    text: str
    model: str
    used_grounding: bool = False
    used_vision: bool = False
    error: str = ""
    cooldown_seconds: int = 0


def _is_rate_limit_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate limit" in msg


class GeminiBrain:
    """Stateless wrapper around google-genai Interactions API with free-tier guardrails."""

    def __init__(self, quota_guard: QuotaGuard) -> None:
        self.quota_guard = quota_guard
        self._client: Any | None = None

    def _ensure_client(self) -> Any:
        api_key = get_gemini_api_key()
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY environment variable is not set. "
                "Set it in Windows cmd with: set GEMINI_API_KEY=your_key"
            )
        if self._client is None:
            try:
                from google import genai  # type: ignore
            except ImportError as exc:
                raise RuntimeError(
                    "google-genai SDK is not installed. Run: pip install google-genai"
                ) from exc
            self._client = genai.Client(api_key=api_key)
        return self._client

    def ask(
        self,
        agent: AgentConfig,
        user_prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/jpeg",
    ) -> GeminiResponse:
        allowed, wait_seconds, reason = self.quota_guard.can_send()
        if not allowed:
            return GeminiResponse(
                text="",
                model=agent.gemini_free_model,
                error=reason,
                cooldown_seconds=wait_seconds,
            )

        try:
            client = self._ensure_client()
        except Exception as exc:
            return GeminiResponse(
                text="",
                model=agent.gemini_free_model,
                error=str(exc),
            )

        content_blocks: list[dict[str, Any]] = []
        used_vision = bool(image_bytes and agent.vision_on_demand)
        if used_vision and image_bytes:
            content_blocks.append(
                {
                    "type": "image",
                    "mime_type": image_mime,
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            )
        content_blocks.append({"type": "text", "text": user_prompt})

        kwargs: dict[str, Any] = {
            "model": agent.gemini_free_model,
            "input": content_blocks if used_vision else user_prompt,
            "system_instruction": agent.system_prompt,
            "store": False,
        }
        if agent.grounding_enabled:
            kwargs["tools"] = [{"type": "google_search"}]

        self.quota_guard.record_request()
        try:
            if hasattr(client, "interactions"):
                interaction = client.interactions.create(**kwargs)
                text = (getattr(interaction, "output_text", None) or "").strip()
            else:
                # Fallback for older google-genai releases lacking client.interactions.
                from google.genai import types  # type: ignore

                parts: list[Any] = []
                if used_vision and image_bytes:
                    parts.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))
                parts.append(user_prompt)
                cfg = types.GenerateContentConfig(
                    system_instruction=agent.system_prompt,
                    tools=[types.Tool(google_search=types.GoogleSearch())]
                    if agent.grounding_enabled
                    else None,
                )
                resp = client.models.generate_content(
                    model=agent.gemini_free_model,
                    contents=parts,
                    config=cfg,
                )
                text = (getattr(resp, "text", None) or "").strip()

            self.quota_guard.record_success()
            return GeminiResponse(
                text=text or "I received an empty response from Gemini.",
                model=agent.gemini_free_model,
                used_grounding=agent.grounding_enabled,
                used_vision=used_vision,
            )
        except Exception as exc:
            msg = str(exc)
            if _is_rate_limit_error(exc):
                cooldown = self.quota_guard.record_rate_limit(msg)
                return GeminiResponse(
                    text="",
                    model=agent.gemini_free_model,
                    error=(
                        f"Gemini free-tier quota exceeded (HTTP 429). "
                        f"Cooling down for {cooldown}s. Try a Flash-Lite model or wait."
                    ),
                    cooldown_seconds=cooldown,
                )
            if "404" in msg or "not found" in msg.lower():
                return GeminiResponse(
                    text="",
                    model=agent.gemini_free_model,
                    error=(
                        f"Model '{agent.gemini_free_model}' returned 404. "
                        "Verify active AI Studio free-tier model IDs in agents.json."
                    ),
                )
            if "401" in msg or "403" in msg or "api_key_invalid" in msg.lower():
                return GeminiResponse(
                    text="",
                    model=agent.gemini_free_model,
                    error="GEMINI_API_KEY was rejected (401/403). Check your environment variable.",
                )
            return GeminiResponse(
                text="",
                model=agent.gemini_free_model,
                error=f"Gemini request failed: {msg}",
            )

    def cleanup_dictation(self, raw_text: str, model: str = "gemini-3.5-flash-lite") -> str:
        """Optional light punctuation/casing cleanup via Flash-Lite (respects QuotaGuard)."""
        allowed, _, _ = self.quota_guard.can_send()
        if not allowed or not get_gemini_api_key():
            return raw_text
        try:
            client = self._ensure_client()
            self.quota_guard.record_request()
            prompt = (
                "Fix only punctuation and capitalization in the following dictated text. "
                "Do not add commentary, quotes, or change words:\n\n" + raw_text
            )
            if hasattr(client, "interactions"):
                res = client.interactions.create(model=model, input=prompt, store=False)
                cleaned = (getattr(res, "output_text", None) or "").strip()
            else:
                res = client.models.generate_content(model=model, contents=prompt)
                cleaned = (getattr(res, "text", None) or "").strip()
            self.quota_guard.record_success()
            return cleaned or raw_text
        except Exception as exc:
            if _is_rate_limit_error(exc):
                self.quota_guard.record_rate_limit(str(exc))
            return raw_text
