"""FastAPI app exposing scenarios + detection results.

Endpoints:

* ``GET /api/health``                Liveness probe.
* ``GET /api/scenarios``             List built-in scenarios + descriptions.
* ``GET /api/detectors``             List detectors and what they look for.
* ``POST /api/run``                  Run a scenario and return the incident report.
* ``GET /``                          Static dashboard (HTML/JS/CSS).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from sandbox.core.events import EventType
from sandbox.reporting import report_to_dict
from sandbox.scenarios import (
    SCENARIOS,
    build_default_detection_engine,
    list_scenarios,
    load_scenario,
)


class RunRequest(BaseModel):
    scenario: str = Field(..., description="Scenario name from /api/scenarios")
    seed: int = Field(1337, description="RNG seed for deterministic playback")


def _events_for_player(sim, player_id: str, max_events: int = 800) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ev in sim.events:
        if ev.player_id != player_id:
            continue
        if ev.type is EventType.SNAPSHOT:
            payload = {
                "x": round(ev.payload.position.x, 3),
                "y": round(ev.payload.position.y, 3),
                "z": round(ev.payload.position.z, 3),
                "yaw": round(ev.payload.yaw, 3),
                "pitch": round(ev.payload.pitch, 3),
            }
        elif ev.type is EventType.INPUT:
            payload = {
                "fire": ev.payload.fire,
                "mouse_dx": round(ev.payload.mouse_dx, 4),
                "mouse_dy": round(ev.payload.mouse_dy, 4),
            }
        elif ev.type is EventType.SHOT:
            payload = {
                "hit": ev.payload.hit,
                "headshot": ev.payload.headshot,
                "target_visible": ev.payload.target_visible,
                "target_id": ev.payload.target_id,
            }
        elif ev.type is EventType.PACKET:
            payload = {"seq": ev.payload.seq, "rtt_ms": round(ev.payload.rtt_ms, 2)}
        elif ev.type is EventType.INTEGRITY:
            payload = {
                "checksum": ev.payload.code_checksum,
                "modules": list(ev.payload.loaded_modules),
                "debugger_present": ev.payload.debugger_present,
            }
        else:
            payload = {}
        out.append({"tick": ev.tick, "t": round(ev.t, 4), "type": ev.type.value, "payload": payload})
        if len(out) >= max_events:
            break
    return out


def create_app() -> FastAPI:
    app = FastAPI(
        title="Cheat Detection Sandbox",
        version="0.1.0",
        description=(
            "Educational web dashboard for the Cheat Detection Sandbox. Run a "
            "scenario, see what each detector flags, and study why."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    static_dir = Path(__file__).resolve().parent / "static"

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/scenarios")
    def scenarios() -> list[dict[str, Any]]:
        return [
            {
                "name": s.name,
                "summary": s.summary,
                "expected_signals": list(s.expected_signals),
            }
            for s in list_scenarios()
        ]

    @app.get("/api/detectors")
    def detectors() -> list[dict[str, str]]:
        engine = build_default_detection_engine()
        return [
            {
                "name": d.name,
                "description": d.description,
                "summary": d.educational_summary(),
            }
            for d in engine.detectors
        ]

    @app.post("/api/run")
    def run(req: RunRequest) -> dict[str, Any]:
        if req.scenario not in SCENARIOS:
            raise HTTPException(status_code=404, detail=f"unknown scenario: {req.scenario}")
        sim = load_scenario(req.scenario, seed=req.seed)
        engine = build_default_detection_engine()
        report = engine.analyze(sim)
        result = report_to_dict(report)
        result["timeline"] = {
            p.player_id: _events_for_player(sim, p.player_id) for p in sim.players
        }
        result["scenario_summary"] = SCENARIOS[req.scenario].summary
        return result

    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(str(static_dir / "index.html"))

    return app


app = create_app()
