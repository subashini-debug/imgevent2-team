(() => {
  const initialNode = document.getElementById("initialStateJson");
  let appState = initialNode ? JSON.parse(initialNode.textContent) : {
    event_title: "Live Event Leaderboard",
    team_count: 0,
    teams: [],
    leaderboard: [],
    updated_at: ""
  };

  const page = document.body.dataset.page || "register";

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function showFeedback(elementId, message, type = "success") {
    const el = document.getElementById(elementId);
    if (!el) return;
    el.textContent = message;
    el.className = `feedback ${type}`;
  }

  async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || `Request failed (${response.status})`);
    }
    return data;
  }

  function updateSharedHeader(state) {
    const titleEl = document.getElementById("eventTitleHeading");
    if (titleEl) titleEl.textContent = state.event_title;

    const metaEl = document.getElementById("teamCountMeta");
    if (metaEl) {
      const count = state.team_count ?? 0;
      metaEl.textContent = `${count} ${count === 1 ? "team" : "teams"} registered`;
    }
  }

  function renderRegisterPage(state) {
    const countBadge = document.getElementById("rosterCountBadge");
    if (countBadge) countBadge.textContent = state.team_count ?? 0;

    const listEl = document.getElementById("registeredTeamsList");
    if (!listEl) return;

    if (!state.teams || state.teams.length === 0) {
      listEl.innerHTML = `<div class="empty-state">No teams registered yet. Be the first to enter your team name!</div>`;
      return;
    }

    listEl.innerHTML = state.teams
      .map((team) => `
        <div class="roster-item">
          <div>
            <div class="roster-name">${escapeHtml(team.name)}</div>
            ${team.members ? `<div class="roster-members">${escapeHtml(team.members)}</div>` : ""}
          </div>
          <div class="roster-score">${escapeHtml(team.score)} pts</div>
        </div>
      `)
      .join("");
  }

  function renderLeaderboardPage(state) {
    const titleEl = document.getElementById("leaderboardEventTitle");
    if (titleEl) titleEl.textContent = state.event_title;

    const countEl = document.getElementById("statTeamCount");
    if (countEl) countEl.textContent = state.team_count ?? 0;

    const topScoreEl = document.getElementById("statTopScore");
    const leaderboard = state.leaderboard || [];
    if (topScoreEl) {
      topScoreEl.textContent = leaderboard.length > 0 ? leaderboard[0].score : 0;
    }

    const updatedEl = document.getElementById("lastUpdatedLabel");
    if (updatedEl && state.updated_at) {
      const dt = new Date(state.updated_at);
      updatedEl.textContent = Number.isNaN(dt.getTime())
        ? `Updated ${state.updated_at}`
        : `Last updated ${dt.toLocaleTimeString()}`;
    }

    const podiumEl = document.getElementById("podiumGrid");
    if (podiumEl) {
      const topThree = leaderboard.slice(0, 3);
      if (topThree.length === 0) {
        podiumEl.innerHTML = "";
      } else {
        podiumEl.innerHTML = topThree
          .map((team, idx) => `
            <article class="podium-card podium-${idx + 1}">
              <div class="row-between">
                <span class="rank-pill rank-${team.rank <= 3 ? team.rank : 3}">#${team.rank}</span>
                <span class="muted small">${team.rank === 1 ? "Leader" : `Rank ${team.rank}`}</span>
              </div>
              <h3>${escapeHtml(team.name)}</h3>
              ${team.members ? `<p class="muted small">${escapeHtml(team.members)}</p>` : ""}
              ${team.note ? `<p class="muted small">${escapeHtml(team.note)}</p>` : ""}
              <div class="podium-score">${escapeHtml(team.score)} <span class="muted small">pts</span></div>
            </article>
          `)
          .join("");
      }
    }

    const tableContainer = document.getElementById("leaderboardTableContainer");
    if (!tableContainer) return;

    if (leaderboard.length === 0) {
      tableContainer.innerHTML = `<div class="empty-state">No teams on the leaderboard yet. Register your team to get started!</div>`;
      return;
    }

    const rowsHtml = leaderboard
      .map((team) => {
        const badgeClass = team.rank <= 3 ? `rank-${team.rank}` : "";
        return `
          <tr>
            <td><span class="rank-pill ${badgeClass}">#${team.rank}</span></td>
            <td>
              <strong>${escapeHtml(team.name)}</strong>
              ${team.members ? `<div class="muted small">${escapeHtml(team.members)}</div>` : ""}
            </td>
            <td class="muted small">${escapeHtml(team.note || "—")}</td>
            <td class="score-cell">${escapeHtml(team.score)}</td>
          </tr>
        `;
      })
      .join("");

    tableContainer.innerHTML = `
      <table>
        <thead>
          <tr>
            <th>Rank</th>
            <th>Team</th>
            <th>Notes</th>
            <th>Score</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    `;
  }

  function stateSignature(state) {
    return JSON.stringify({
      event_title: state.event_title,
      teams: state.teams,
    });
  }

  let lastSignature = stateSignature(appState);

  function renderAll(state, force = false) {
    const nextSignature = stateSignature(state);
    appState = state;
    updateSharedHeader(state);
    if (!force && nextSignature === lastSignature) {
      return;
    }
    lastSignature = nextSignature;
    if (page === "register") renderRegisterPage(state);
    if (page === "leaderboard") renderLeaderboardPage(state);
  }

  let refreshInFlight = false;

  async function refreshState() {
    if (refreshInFlight) return;
    refreshInFlight = true;
    try {
      const fresh = await apiRequest("/api/state");
      renderAll(fresh);
    } catch {
      // Keep existing state if organizer server is temporarily unreachable.
    } finally {
      refreshInFlight = false;
    }
  }

  function bindRegisterHandlers() {
    const form = document.getElementById("registerTeamForm");
    if (!form) return;

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const nameInput = document.getElementById("teamNameInput");
      const membersInput = document.getElementById("teamMembersInput");
      const submitBtn = document.getElementById("registerSubmitBtn");

      const name = nameInput.value.trim();
      const members = membersInput.value.trim();
      if (!name) {
        showFeedback("registerFeedback", "Please enter a team name.", "error");
        return;
      }

      submitBtn.disabled = true;
      try {
        const res = await apiRequest("/api/teams", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, members }),
        });
        nameInput.value = "";
        membersInput.value = "";
        renderAll(res.state);
        showFeedback(
          "registerFeedback",
          `Team "${res.team.name}" is registered!`,
          "success"
        );
      } catch (err) {
        showFeedback("registerFeedback", err.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });
  }

  function connectLiveUpdates() {
    const dot = document.getElementById("liveStatusDot");
    const text = document.getElementById("liveStatusText");

    setInterval(() => {
      if (document.visibilityState === "visible") {
        refreshState();
      }
    }, 3000);

    if (typeof EventSource === "undefined") {
      if (dot) dot.classList.add("connected");
      if (text) text.textContent = "Auto-refresh active";
      return;
    }

    const source = new EventSource("/api/events");
    source.addEventListener("connected", () => {
      if (dot) dot.classList.add("connected");
      if (text) text.textContent = "Live updates connected";
    });
    source.addEventListener("state_changed", () => {
      refreshState();
    });
    source.addEventListener("disconnected", () => {
      if (dot) dot.classList.remove("connected");
      if (text) text.textContent = "Organizer server offline — retrying...";
    });
    source.onerror = () => {
      if (dot) dot.classList.remove("connected");
      if (text) text.textContent = "Auto-refresh active (3s)";
    };
  }

  renderAll(appState, true);
  if (page === "register") bindRegisterHandlers();
  connectLiveUpdates();
})();
