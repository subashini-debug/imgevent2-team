# imgevent2-team — Participant Enter-Team & Leaderboard Portal

Participant-facing web app where teams enter their team names (`/`) and view live standings (`/leaderboard`). It connects directly to the **Organizer** service (`imgevent2-org`) via `ORG_API_URL` so registrations, scores, and live updates stay synchronized.

## Quick Start

1. Make sure the Organizer server (`imgevent2-org`) is running (for example on `http://127.0.0.1:8001`).
2. Start the participant portal on port `8002`:

```powershell
cd C:\Users\acer\.gemini\antigravity\scratch\imgevent2_team
$env:ORG_API_URL = "http://127.0.0.1:8001"
python -m uvicorn imgevent2_team.app:app --app-dir src --host 127.0.0.1 --port 8002
```

Then open:
- **Enter Team:** http://127.0.0.1:8002/
- **Live Leaderboard:** http://127.0.0.1:8002/leaderboard

## Configuration

- `ORG_API_URL` — Base URL of the organizer service (`imgevent2-org`). Defaults to `http://127.0.0.1:8001`.

## Running Tests

```powershell
pytest
```
