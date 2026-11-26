"""FastAPI participant app proxying team registration and leaderboard state to the organizer server."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_ORG_API_URL = "http://127.0.0.1:8001"


class TeamCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    members: str = Field(default="", max_length=160)


def _fallback_state() -> dict[str, object]:
    return {
        "event_title": "Live Event Leaderboard",
        "team_count": 0,
        "teams": [],
        "leaderboard": [],
        "updated_at": "",
        "org_connected": False,
    }


def create_app(
    org_api_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Create the participant-facing FastAPI application."""
    base_url = (
        org_api_url or os.getenv("ORG_API_URL", DEFAULT_ORG_API_URL)
    ).rstrip("/")

    templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

    app = FastAPI(
        title="Team Entry & Leaderboard Portal",
        version="0.1.0",
        description="Participant portal connected to the Organizer Leaderboard server.",
    )
    app.state.org_api_url = base_url

    app.mount(
        "/static",
        StaticFiles(directory=str(BASE_DIR / "static")),
        name="static",
    )

    def make_client(timeout: float | None = 10.0) -> httpx.AsyncClient:
        kwargs: dict[str, object] = {
            "base_url": base_url,
            "timeout": timeout,
        }
        if transport is not None:
            kwargs["transport"] = transport
        return httpx.AsyncClient(**kwargs)

    async def fetch_org_state() -> tuple[dict[str, object], str | None]:
        try:
            async with make_client(timeout=5.0) as client:
                response = await client.get("/api/state")
                response.raise_for_status()
                data = response.json()
                data["org_connected"] = True
                return data, None
        except httpx.HTTPError as exc:
            return _fallback_state(), (
                f"Cannot reach organizer server at {base_url} ({exc})."
            )

    @app.get("/", response_class=HTMLResponse)
    async def enter_team_page(request: Request) -> HTMLResponse:
        snapshot, org_error = await fetch_org_state()
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "active_tab": "register",
                "event_title": snapshot["event_title"],
                "initial_state": snapshot,
                "org_error": org_error,
                "org_api_url": base_url,
            },
        )

    @app.get("/leaderboard", response_class=HTMLResponse)
    async def leaderboard_page(request: Request) -> HTMLResponse:
        snapshot, org_error = await fetch_org_state()
        return templates.TemplateResponse(
            request,
            "leaderboard.html",
            {
                "active_tab": "leaderboard",
                "event_title": snapshot["event_title"],
                "initial_state": snapshot,
                "org_error": org_error,
                "org_api_url": base_url,
            },
        )

    @app.get("/api/health")
    async def healthcheck() -> dict[str, object]:
        _, org_error = await fetch_org_state()
        return {
            "status": "ok",
            "org_api_url": base_url,
            "org_connected": org_error is None,
        }

    @app.get("/api/state")
    async def get_state() -> JSONResponse:
        try:
            async with make_client(timeout=5.0) as client:
                upstream = await client.get("/api/state")
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Organizer server unreachable at {base_url}: {exc}",
            ) from exc

        return JSONResponse(
            content=upstream.json(),
            status_code=upstream.status_code,
        )

    @app.post("/api/teams", status_code=status.HTTP_201_CREATED)
    async def create_team(payload: TeamCreateRequest) -> Response:
        try:
            async with make_client(timeout=8.0) as client:
                upstream = await client.post(
                    "/api/teams",
                    json=payload.model_dump(),
                )
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Organizer server unreachable at {base_url}: {exc}",
            ) from exc

        return JSONResponse(
            content=upstream.json(),
            status_code=upstream.status_code,
        )

    @app.get("/api/events")
    async def stream_events() -> StreamingResponse:
        async def relay() -> AsyncIterator[bytes]:
            try:
                async with make_client(timeout=None) as client:
                    async with client.stream("GET", "/api/events") as upstream:
                        async for chunk in upstream.aiter_bytes():
                            yield chunk
            except httpx.HTTPError:
                yield b"event: disconnected\ndata: org_unreachable\n\n"

        return StreamingResponse(
            relay(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            },
        )

    return app


app = create_app()
