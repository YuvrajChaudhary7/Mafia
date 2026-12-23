const socket = io();
const toast = (msg) => {
  const t = document.getElementById("toast");
  if (!t) return alert(msg);
  t.textContent = msg;
  t.hidden = false;
  setTimeout(() => (t.hidden = true), 3200);
};
const escapeHtml = (str) => String(str).replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[ch]));
const initials = (name) => String(name || "?").trim().split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();
const store = {
  get playerId() { return localStorage.getItem(`mafia:${window.ROOM_CODE || "home"}:player`); },
  get sessionToken() { return localStorage.getItem(`mafia:${window.ROOM_CODE || "home"}:session`); },
  setPlayer(code, id, token) {
    localStorage.setItem(`mafia:${code}:player`, id);
    localStorage.setItem(`mafia:${code}:session`, token);
  },
};

const SETTING_GROUPS = [
  {
    title: "Players",
    hint: "Minimum 5 player seats: 1 Mafia, 1 Doctor, 1 Detective, 1 Tracker + 1 Citizen. Silencer joins at 6, Vampire at 7, second Doctor at 8; from 9 players the full role set (Godfather & Jester included) is dealt and Citizens fill the rest. With Host Plays off the host is not a seat.",
    fields: [
      ["min_players", "Min players", "number"],
      ["max_players", "Max players", "number"],
      ["afk_timeout_minutes", "AFK timeout (min, 0 = off)", "number"],
    ],
  },
  {
    title: "Timers (seconds)",
    hint: "Shown to everyone; the host advances phases.",
    fields: [
      ["night_duration", "Night", "number"],
      ["discussion_duration", "Discussion", "number"],
      ["voting_duration", "Voting", "number"],
    ],
  },
  {
    title: "Rules",
    hint: "",
    fields: [
      ["timers_enabled", "Auto phase timers", "checkbox"],
      ["host_plays", "Host plays (off = host only conducts, not a seat)", "checkbox"],
      ["secret_voting", "Secret voting", "checkbox"],
      ["role_reveal", "Role reveal on death", "checkbox"],
      ["random_events", "Random events", "checkbox"],
      ["personal_suspicion", "Suspicion boards", "checkbox"],
      ["hidden_objectives", "Secret objectives", "checkbox"],
      ["last_will", "Last will", "checkbox"],
      ["ghost_mode", "Ghost mode", "checkbox"],
      ["role_stealing", "Role stealing", "checkbox"],
      ["debug_mode", "Debug mode (host only)", "checkbox"],
    ],
  },
];

function homeWire() {
  const createBtn = document.getElementById("createBtn");
  if (!createBtn) return;
  createBtn.onclick = () => socket.emit("create_room", { name: document.getElementById("name").value });
  document.getElementById("joinBtn").onclick = () => socket.emit("join_room", {
    name: document.getElementById("name").value,
    code: document.getElementById("roomCode").value,
  });
}

function lobbyWire() {
  if (!window.ROOM_CODE) return;
  socket.emit("watch_room", { code: window.ROOM_CODE, player_id: store.playerId, session_token: store.sessionToken });
  document.getElementById("startBtn").onclick = () => socket.emit("start_game", { code: window.ROOM_CODE, player_id: store.playerId });
  document.getElementById("fillBotsBtn").onclick = () => socket.emit("fill_bots", { code: window.ROOM_CODE, player_id: store.playerId });
  const readyBtn = document.getElementById("readyBtn");
  if (readyBtn) {
    readyBtn.onclick = () => {
      const me = window.__lastRoomState?.players?.find(p => p.id === store.playerId);
      socket.emit("toggle_ready", { code: window.ROOM_CODE, player_id: store.playerId, ready: !(me?.ready) });
    };
  }
  document.getElementById("leaveBtn").onclick = () => {
    socket.emit("leave_room", { code: window.ROOM_CODE, player_id: store.playerId });
    location.href = "/";
  };
  const copyBtn = document.getElementById("copyCodeBtn");
  if (copyBtn) {
    copyBtn.onclick = async () => {
      try {
        await navigator.clipboard.writeText(window.ROOM_CODE);
        copyBtn.textContent = "Copied!";
      } catch {
        copyBtn.textContent = window.ROOM_CODE;
      }
      setTimeout(() => (copyBtn.textContent = "Copy Code"), 1600);
    };
  }
}

function fieldHtml([key, labelText, type], settings, editable) {
  const disabled = editable ? "" : "disabled";
  if (type === "checkbox") {
    return `<label>${labelText}<input data-setting="${key}" type="checkbox" ${settings[key] ? "checked" : ""} ${disabled}></label>`;
  }
  return `<label>${labelText}<input data-setting="${key}" type="${type}" value="${settings[key]}" ${disabled}></label>`;
}

function renderSettings(settings, editable) {
  const root = document.getElementById("settings");
  if (!root || !settings) return;
  const lock = editable ? "" : `<p class="fine host-lock">🔒 Only the host can change settings. Values shown are what the host configured.</p>`;
  root.innerHTML = lock + SETTING_GROUPS.map(group => `
    <div class="settings-group">
      <h3>${group.title}</h3>
      ${group.hint ? `<p class="fine">${group.hint}</p>` : ""}
      <div class="settings-fields">
        ${group.fields.map(field => fieldHtml(field, settings, editable)).join("")}
      </div>
    </div>
  `).join("") + `
    <div class="settings-group settings-group-wide">
      <h3>Random event pool</h3>
      <p class="fine">Nights have a 35% chance to draw from the enabled events.</p>
      <div class="settings-fields events">
        ${Object.entries(settings.enabled_events || {}).map(([key, value]) => `
          <label class="event-toggle"><input data-event="${key}" type="checkbox" ${value ? "checked" : ""} ${editable ? "" : "disabled"}><span>${key.replaceAll("_", " ")}</span></label>
        `).join("")}
      </div>
    </div>
  `;
  if (!editable) return;
  root.querySelectorAll("input[data-setting]").forEach(input => {
    input.onchange = () => {
      const key = input.dataset.setting;
      const value = input.type === "checkbox" ? input.checked : Number(input.value);
      socket.emit("update_settings", { code: window.ROOM_CODE, player_id: store.playerId, settings: { [key]: value } });
    };
  });
  root.querySelectorAll("input[data-event]").forEach(input => {
    input.onchange = () => {
      socket.emit("update_settings", { code: window.ROOM_CODE, player_id: store.playerId, settings: { enabled_events: { [input.dataset.event]: input.checked } } });
    };
  });
}

socket.on("room_created", data => {
  store.setPlayer(data.code, data.player_id, data.session_token);
  location.href = data.url;
});
socket.on("joined_room", data => {
  store.setPlayer(data.code, data.player_id, data.session_token);
  location.href = data.url;
});
socket.on("room_state", state => {
  window.__lastRoomState = state;
  const me = state.players.find(p => p.id === store.playerId);
  const isHost = Boolean(me?.host);
  const list = document.getElementById("players");
  if (list) {
    list.innerHTML = state.players.map(p => `
      <li class="${p.connected ? "" : "offline"}">
        <span class="avatar">${escapeHtml(initials(p.name))}</span>
        <span class="p-name">${escapeHtml(p.name)}${p.host ? " · host" : ""}${p.id === store.playerId ? " (you)" : ""}${p.bot ? " · bot" : ""}</span>
        <em class="${p.ready ? "ready-yes" : ""}">${p.ready ? "ready ✓" : p.connected ? "waiting" : "offline"}</em>
        ${isHost && !p.host ? `<button class="kick-btn" data-kick="${p.id}">Kick</button>` : ""}
      </li>
    `).join("");
    list.querySelectorAll("[data-kick]").forEach(btn => {
      btn.onclick = () => socket.emit("kick_player", { code: window.ROOM_CODE, player_id: store.playerId, target_id: btn.dataset.kick });
    });
    const count = document.getElementById("playerCount");
    if (count) count.textContent = `${state.players.length}/${state.settings.max_players}`;
    const humans = state.players.filter(p => !p.bot);
    const readyCount = humans.filter(p => p.ready).length;
    const hint = document.getElementById("readyHint");
    if (hint) {
      hint.textContent = humans.length && readyCount === humans.length
        ? "All players are ready — the next game starts on its own..."
        : `Ready-check: ${readyCount}/${humans.length} players ready. When everyone is ready, the game starts on its own.`;
    }
    const readyBtn = document.getElementById("readyBtn");
    if (readyBtn) {
      readyBtn.classList.toggle("is-ready", Boolean(me?.ready));
      readyBtn.textContent = me?.ready ? `Ready ✓ (${readyCount}/${humans.length}) — tap to unready` : `I'm Ready (${readyCount}/${humans.length})`;
    }
    const startBtn = document.getElementById("startBtn");
    const fillBtn = document.getElementById("fillBotsBtn");
    if (startBtn) {
      startBtn.disabled = !isHost;
      startBtn.textContent = isHost ? "Start Game (host)" : "Waiting for host...";
    }
    if (fillBtn) fillBtn.hidden = !isHost;
  }
  renderSettings(state.settings, isHost);
});
socket.on("game_started", data => { location.href = data.url; });
socket.on("player_kicked", data => {
  if (window.ROOM_CODE) {
    localStorage.removeItem(`mafia:${window.ROOM_CODE}:player`);
    localStorage.removeItem(`mafia:${window.ROOM_CODE}:session`);
  }
  toast("The host removed you from this room.");
  setTimeout(() => { location.href = data.url || "/"; }, 500);
});
socket.on("error_message", data => toast(data.message));

homeWire();
lobbyWire();
