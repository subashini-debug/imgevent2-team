"""Tests for the imgevent2-team participant portal connected to the organizer app."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from imgevent2_team.app import create_app as create_team_app

os.environ.setdefault(
    "DATABASE_PATH",
    str(Path(tempfile.gettempdir()) / "imgevent2_team_import_unused.db"),
)

ORG_SRC = Path(__file__).resolve().parents[2] / "team_leaderboard" / "src"
if str(ORG_SRC) not in sys.path:
    sys.path.insert(0, str(ORG_SRC))

from team_leaderboard.app import create_app as create_org_app  # noqa: E402


@pytest.fixture()
def apps(tmp_path: Path) -> tuple[TestClient, TestClient]:
    org_app = create_org_app(db_path=tmp_path / "shared_org.db")
    org_client = TestClient(org_app)
    team_app = create_team_app(
        org_api_url="http://org.local",
        transport=httpx.ASGITransport(app=org_app),
    )
    team_client = TestClient(team_app)
    return team_client, org_client


def test_participant_pages_render_and_organizer_route_absent(
    apps: tuple[TestClient, TestClient],
) -> None:
    team_client, _ = apps

    home = team_client.get("/")
    assert home.status_code == 200
    assert "Enter Your Team Name" in home.text

    board = team_client.get("/leaderboard")
    assert board.status_code == 200
    assert "Full Rankings" in board.text

    assert team_client.get("/organizer").status_code == 404


def test_team_registration_shares_state_with_organizer_scoring(
    apps: tuple[TestClient, TestClient],
) -> None:
    team_client, org_client = apps

    reg1 = team_client.post(
        "/api/teams",
        json={"name": "Solar Sparks", "members": "Ava, Leo"},
    )
    assert reg1.status_code == 201
    team1 = reg1.json()["team"]

    reg2 = team_client.post(
        "/api/teams",
        json={"name": "Lunar Wolves"},
    )
    assert reg2.status_code == 201
    team2 = reg2.json()["team"]

    # Duplicate rejection passes through cleanly
    dup = team_client.post("/api/teams", json={"name": "solar sparks"})
    assert dup.status_code == 409

    # Organizer scores both teams on the org server
    org_client.patch(f"/api/teams/{team1['id']}/score", json={"score": 75, "note": "Round 1"})
    org_client.patch(f"/api/teams/{team2['id']}/score", json={"score": 92, "note": "Finals"})

    # Participant portal sees the updated rankings
    state = team_client.get("/api/state").json()
    assert [(row["name"], row["score"], row["rank"]) for row in state["leaderboard"]] == [
        ("Lunar Wolves", 92, 1),
        ("Solar Sparks", 75, 2),
    ]


def test_graceful_handling_when_organizer_server_is_unreachable() -> None:
    async def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    offline_app = create_team_app(
        org_api_url="http://127.0.0.1:9999",
        transport=httpx.MockTransport(failing_handler),
    )
    client = TestClient(offline_app)

    page = client.get("/")
    assert page.status_code == 200
    assert "Organizer server is not reachable" in page.text

    api_res = client.get("/api/state")
    assert api_res.status_code == 502
