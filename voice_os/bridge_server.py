"""Optional localhost-only FastAPI bridge for local IPC/automation.

Strictly binds to 127.0.0.1 so other devices on your LAN cannot invoke agents.
"""
from __future__ import annotations

from typing import Any, Callable

from config import BRIDGE_HOST, BRIDGE_PORT, FREE_TIER_PRIVACY_NOTICE
from models import AgentConfig


def build_bridge_app(
    agent_manager: Any,
    quota_guard: Any,
    get_status_snapshot: Callable[[], dict[str, Any]],
    invoke_agent: Callable[[str, str, bool], dict[str, Any]],
    reload_registry: Callable[[], None],
):
    from fastapi import FastAPI, HTTPException  # type: ignore
    from pydantic import BaseModel  # type: ignore

    app = FastAPI(title="Voice OS Local IPC Bridge", version="1.0.0")

    class InvokePayload(BaseModel):
        agent_id: str | None = None
        prompt: str
        capture_screen: bool = False

    class AgentPayload(BaseModel):
        id: str
        name: str
        domain: str
        system_prompt: str
        accent_color: str = "#2563EB"
        voice_preset: str = "en-US-AriaNeural"
        hotkey: str = ""
        gemini_free_model: str = "gemini-helium"
        vision_on_demand: bool = True
        dictation_enabled: bool = True
        grounding_enabled: bool = False

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "bind": f"{BRIDGE_HOST}:{BRIDGE_PORT}"}

    @app.get("/status")
    def status() -> dict[str, Any]:
        return {
            "runtime": get_status_snapshot(),
            "quota": quota_guard.stats(),
        }

    @app.get("/privacy")
    def privacy() -> dict[str, str]:
        return {"notice": FREE_TIER_PRIVACY_NOTICE}

    @app.get("/agents")
    def list_agents() -> dict[str, Any]:
        return {
            "default_agent_id": agent_manager.default_agent_id,
            "dictation_hotkey": agent_manager.dictation_hotkey,
            "agents": [a.to_dict() for a in agent_manager.list_agents()],
        }

    @app.post("/agents")
    def create_agent(payload: AgentPayload) -> dict[str, Any]:
        try:
            created = agent_manager.add_agent(AgentConfig.from_dict(payload.model_dump()))
            return created.to_dict()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.put("/agents/{agent_id}")
    def update_agent(agent_id: str, payload: AgentPayload) -> dict[str, Any]:
        try:
            updated = agent_manager.update_agent(
                agent_id, AgentConfig.from_dict(payload.model_dump())
            )
            return updated.to_dict()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/agents/{agent_id}/duplicate")
    def duplicate_agent(agent_id: str) -> dict[str, Any]:
        try:
            return agent_manager.duplicate_agent(agent_id).to_dict()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/agents/{agent_id}")
    def delete_agent(agent_id: str) -> dict[str, bool]:
        try:
            agent_manager.delete_agent(agent_id)
            return {"deleted": True}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/reload")
    def reload_config() -> dict[str, Any]:
        reload_registry()
        return {"reloaded": True, "count": len(agent_manager.list_agents())}

    @app.post("/invoke")
    def invoke(payload: InvokePayload) -> dict[str, Any]:
        target_id = (payload.agent_id or agent_manager.default_agent_id).strip().lower()
        return invoke_agent(target_id, payload.prompt, payload.capture_screen)

    return app
