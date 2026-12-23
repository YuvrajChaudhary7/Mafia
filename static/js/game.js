const socket = io();
const code = window.ROOM_CODE;
const playerId = localStorage.getItem(`mafia:${code}:player`);
const sessionToken = localStorage.getItem(`mafia:${code}:session`);
let publicState = null;
let privateState = null;
let lastSceneKey = "";
const $ = (id) => document.getElementById(id);
const uiState = {
  playersOpen: localStorage.getItem(`mafia:${code}:playersOpen`) !== "0",
  privateOpen: localStorage.getItem(`mafia:${code}:privateOpen`) === "1",
  suspicionOpen: localStorage.getItem(`mafia:${code}:suspicionOpen`) === "1",
  sections: {
    role: localStorage.getItem(`mafia:${code}:section:role`) === "1",
    journal: localStorage.getItem(`mafia:${code}:section:journal`) === "1",
    feed: localStorage.getItem(`mafia:${code}:section:feed`) !== "0",
    will: localStorage.getItem(`mafia:${code}:section:will`) === "1",
    notes: localStorage.getItem(`mafia:${code}:section:notes`) === "1",
  },
};
const toast = (msg) => {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  setTimeout(() => (t.hidden = true), 3200);
};

const NIGHT_PHASES = new Set(["RANDOM_EVENT", "MAFIA_PHASE", "DOCTOR_1_PHASE", "DOCTOR_2_PHASE", "DETECTIVE_PHASE", "TRACKER_PHASE", "VAMPIRE_PHASE", "SILENCER_PHASE", "NIGHT_RESOLUTION"]);
const DAY_PHASES = new Set(["DISCUSSION", "VOTING", "VOTE_RESOLUTION"]);
const PHASE_SUB = {
  RANDOM_EVENT: "The fates stir... strange omens may be at play.",
  MAFIA_PHASE: "The Mafia are choosing their victim.",
  DOCTOR_1_PHASE: "The first Doctor makes the rounds.",
  DOCTOR_2_PHASE: "The second Doctor makes the rounds.",
  DETECTIVE_PHASE: "The Detective is investigating.",
  TRACKER_PHASE: "The Tracker follows the shadows.",
  VAMPIRE_PHASE: "The Vampires stalk a new victim.",
  SILENCER_PHASE: "The Silencer picks tomorrow's mute.",
  NIGHT_RESOLUTION: "Dawn approaches... fates are decided.",
  DISCUSSION: "Talk it out. Who can you trust?",
  VOTING: "Decide together who to eliminate.",
  VOTE_RESOLUTION: "The votes are counted.",
};
const FEED_ICONS = { moon: "🌙", sun: "☀️", skull: "💀", vote: "⚖️", check: "✅", search: "🔍", eye: "👁️", shield: "🛡️", storm: "⚡", trophy: "🏆", mute: "🤫", fang: "🧛" };
const STEPS = [{ label: "Night" }, { label: "Dawn" }, { label: "Day" }, { label: "Verdict" }];
const CHAT_TABS = { ghost: "👻 Ghosts" };
const ROLE_SIGILS = { godfather: "👔", mafia: "🔪", doctor: "💉", detective: "🔍", tracker: "👣", silencer: "🤐", citizen: "🧑‍🌾", original_vampire: "🧛", vampire: "🦇", jester: "🎭" };
const FACTION_CLASSES = { Mafia: "faction-mafia", Town: "faction-town", Vampire: "faction-vampire", Independent: "faction-jester" };
let chatLog = { ghost: [] };
let activeChannel = "ghost";
let pendingVote = null;
let lastSceneType = "";
let prevAliveIds = null;

socket.emit("enter_game", { code, player_id: playerId, session_token: sessionToken });
wirePanelControls();

function livingPlayers() {
  return (publicState?.players || []).filter(p => p.alive);
}

function isHost() {
  return Boolean((publicState?.players || []).find(p => p.id === playerId)?.host);
}

function actionNameFor(role) {
  if (!role) return null;
  if (role.key === "godfather" || role.key === "mafia") return "mafia_kill";
  if (role.key === "original_vampire" || role.key === "vampire") return "convert";
  return role.action || null;
}

function spawnConfetti() {
  const stage = $("stage");
  if (!stage) return;
  const colors = ["#d9ad5f", "#b83c45", "#5dbb86", "#f2e8d5", "#8f6fd3"];
  for (let i = 0; i < 44; i++) {
    const bit = document.createElement("span");
    bit.className = "confetti";
    bit.style.left = Math.random() * 100 + "%";
    bit.style.background = colors[i % colors.length];
    bit.style.animationDelay = (Math.random() * 0.9).toFixed(2) + "s";
    bit.style.animationDuration = (2.2 + Math.random() * 1.8).toFixed(2) + "s";
    stage.appendChild(bit);
    setTimeout(() => bit.remove(), 5200);
  }
}

function renderGhostLock() {
  const scene = $("scene");
  const role = privateState?.role;
  document.body.classList.remove("night-mode", "day-mode");
  document.body.classList.add("over-mode", "ghost-locked");
  $("chatPanel").hidden = true;
  $("countdown").hidden = true;
  const hostTools = document.querySelector(".host-tools");
  if (hostTools) hostTools.hidden = true;
  scene.innerHTML = `<article class="scene-card ghost-lock-card">
    ${sceneHead("⚰️", "Eliminated", "You are out", "Ghost Mode is disabled in this room, so the rest of the match stays hidden. Your story is preserved in the match history.")}
    <div class="scene-body">
      ${role ? `<p><strong>Your role:</strong> ${escapeHtml(role.name)} · ${escapeHtml(role.faction)}</p>` : ""}
      <div class="over-actions"><button id="leaveGameBtn">🚪 Leave</button></div>
    </div>
  </article>`;
  const leave = scene.querySelector("#leaveGameBtn");
  if (leave) leave.onclick = () => { socket.emit("leave_game", { code, player_id: playerId }); location.href = "/"; };
}

function renderScene() {
  if (!publicState) return;
  const phase = publicState.phase;
  if (privateState?.ghost_locked && phase !== "GAME_OVER") {
    renderGhostLock();
    return;
  }
  document.body.classList.remove("ghost-locked");
  $("chatPanel").hidden = Boolean(privateState?.alive);
  const over = phase === "GAME_OVER";
  const night = NIGHT_PHASES.has(phase);
  const voting = phase === "VOTING" || phase === "VOTE_RESOLUTION";
  document.body.classList.toggle("night-mode", night && !over);
  document.body.classList.toggle("day-mode", !night && !over);
  document.body.classList.toggle("over-mode", over);

  const sceneType = over ? "over" : night ? "night" : voting ? "vote" : "day";
  if (lastSceneType !== sceneType) {
    if (sceneType === "night") MafiaSound.night();
    if (sceneType === "day" || sceneType === "vote") MafiaSound.day();
    if (sceneType === "over") { MafiaSound.win(); spawnConfetti(); }
    lastSceneType = sceneType;
  }

  const current = over ? STEPS.length : phase === "NIGHT_RESOLUTION" ? 1 : night ? 0 : voting ? 3 : 2;
  const stepper = $("phaseStepper");
  if (stepper) {
    stepper.innerHTML = STEPS.map((step, i) => `
      <span class="step ${i < current ? "done" : ""} ${i === current && !over ? "active" : ""}">${step.label}</span>
    `).join(`<span class="step-line"></span>`);
  }

  const sceneIcon = over ? "🏆" : night ? "🌙" : voting ? "⚖️" : "☀️";
  const cycle = over ? "Game over" : night ? `Night ${publicState.night}` : `Day ${publicState.day}`;
  $("phaseChip").textContent = `${sceneIcon} ${cycle}`;
  $("phaseChip").dataset.scene = over ? "over" : night ? "night" : "day";

  const scene = $("scene");
  let html;
  if (over) html = overCard();
  else if (night) html = nightCard();
  else if (voting) html = voteCard();
  else html = dayCard();
  scene.innerHTML = html;

  wireScene(scene, { night, voting, over });
  if (lastSceneKey !== phase) {
    const card = scene.firstElementChild;
    if (card) {
      card.classList.remove("flash");
      void card.offsetWidth;
      card.classList.add("flash");
    }
    lastSceneKey = phase;
  }
}

function sceneHead(glyph, eyebrow, title, sub) {
  return `
    <div class="scene-head">
      <span class="scene-glyph">${glyph}</span>
      <div>
        <p class="eyebrow">${eyebrow}</p>
        <h1>${title}</h1>
        <p class="scene-sub">${sub}</p>
      </div>
    </div>`;
}

function nightCard() {
  const role = privateState?.role;
  const alive = privateState?.alive;
  const ghost = !alive;
  const sub = PHASE_SUB[publicState.phase] || "The town sleeps.";
  let body;
  if (privateState?.seat_conductor) {
    body = `<p class="silenced-note">🎤 You are the conductor, not a player. Resolve phases, watch the story unfold, and keep the table moving.</p>`;
  } else if (!role && !privateState?.stolen_action) {
    body = `<p class="muted">Waiting for role assignment...</p>`;
  } else if (ghost) {
    body = `<p class="ghost-note">👻 You watch tonight from beyond. Your chronicle keeps recording.</p>`;
  } else if (privateState?.seat_auto_played) {
    body = `<p class="silenced-note">🤖 Host Plays is off — your seat is played automatically. You are conducting this game: watch, resolve phases, and keep the story moving.</p>`;
  } else {
    const ownAction = actionNameFor(role);
    const stolenAction = privateState?.stolen_action;
    const actionName = ownAction || stolenAction;
    const pending = privateState?.pending_action;
    if (actionName) {
      const targets = livingPlayers().filter(p => p.id !== playerId || actionName === "protect");
      const grid = targets.map(p => `<button data-target="${p.id}">${escapeHtml(p.name)}</button>`).join("");
      const stolenNote = !ownAction && stolenAction ? `<p class="silenced-note">✨ Rare Role Stealing: you may use a stolen ability tonight.</p>` : "";
      const pendingNote = pending ? `<p class="pending-note">✅ Locked in: <strong>${pending.target}</strong> — pick another to change your mind.</p>` : `<p class="muted">Pick a target. You can change it until the timer or the host resolves the night.</p>`;
      const isFactionPick = actionName === "mafia_kill" || actionName === "convert";
      const noms = privateState?.faction_nominations || [];
      const nomLabel = actionName === "convert" ? "Coven nominations" : "Mafia nominations";
      const nomBlock = isFactionPick ? `
        <h3>🗳️ ${nomLabel}</h3>
        ${noms.length
          ? noms.map(n => `<div class="faction-nom">🗳️ <strong>${escapeHtml(n.voter)}</strong> → <strong>${escapeHtml(n.target)}</strong></div>`).join("")
          : `<p class="muted">No nominations yet.</p>`}
        <p class="muted">Only the most-nominated target dies (or is converted) — pick the same player together.</p>` : "";
      body = `<h3>Your night ability</h3>${stolenNote}${pendingNote}${nomBlock}<div class="button-grid">${grid}</div>`;
    } else {
      body = `<p class="muted">You have no night ability. Sleep tight — and remember who seemed off today.</p>`;
    }
  }
  return `<article class="scene-card night-card ${ghost ? "ghost-card" : ""}">
    ${sceneHead("🌙", `Night ${publicState.night}`, "Night falls", sub)}
    <div class="scene-body">${body}</div>
  </article>`;
}

function dawnReport() {
  const deaths = publicState.death_announcements || [];
  const items = deaths.length
    ? deaths.map(d => `<div class="dawn-death">💀 <strong>${escapeHtml(d.name)}</strong> died.${d.role ? ` Role: ${escapeHtml(d.role)}.` : ""}${d.last_will ? `<blockquote>${escapeHtml(d.last_will)}</blockquote>` : ""}</div>`).join("")
    : `<p class="muted">Everyone survived the night.</p>`;
  return `<div class="dawn-report"><h3>🌅 Dawn report</h3>${items}</div>`;
}

function dayCard() {
  const alive = privateState?.alive;
  const chips = publicState.players.map(p => `<span class="chip ${p.alive ? "" : "dead"}">${escapeHtml(p.name)}${p.id === playerId ? " (you)" : ""}</span>`).join("");
  const voteGrid = voteGridHtml(alive);
  const body = `
    ${dawnReport()}
    <h3>The town gathers</h3>
    <div class="chip-cloud">${chips}</div>
    ${privateState?.silenced ? `<p class="silenced-note">🤫 You are silenced today — you may vote, but not speak.</p>` : ""}
    <h3>⚖️ Cast an early vote</h3>
    <div class="button-grid">${voteGrid || '<p class="muted">Ghosts cannot vote.</p>'}</div>
    ${pendingVote ? voteConfirmBar() : ""}
  `;
  return `<article class="scene-card day-card ${alive ? "" : "ghost-card"}">
    ${sceneHead("☀️", `Day ${publicState.day}`, "Daylight breaks", PHASE_SUB[publicState.phase] || "The town deliberates.")}
    <div class="scene-body">${body}</div>
  </article>`;
}

function voteConfirmBar() {
  return `<div class="confirm-bar">
    <span>⚖️ Vote to eliminate <strong>${escapeHtml(pendingVote.name)}</strong>? You can change it until votes resolve.</span>
    <span class="confirm-actions">
      <button id="confirmVoteBtn" class="danger">✔ Confirm vote</button>
      <button id="cancelVoteBtn">✖ Cancel</button>
    </span>
  </div>`;
}

function voteGridHtml(alive) {
  if (privateState?.seat_conductor) return '<p class="muted">🎤 Conductors do not vote — you run the game.</p>';
  if (!alive) return '<p class="muted">Ghosts cannot vote.</p>';
  return livingPlayers().filter(p => p.id !== playerId)
    .map(p => `<button data-vote="${p.id}" class="${pendingVote && pendingVote.id === p.id ? "chosen" : ""}">${escapeHtml(p.name)}</button>`)
    .join("");
}

function voteCard() {
  const alive = privateState?.alive;
  const cast = publicState.votes_cast ?? 0;
  const total = publicState.living_count ?? 0;
  const pct = total ? Math.round((cast / total) * 100) : 0;
  const voteGrid = voteGridHtml(alive);
  const body = `
    <div class="vote-progress">
      <span>${cast} / ${total} votes in</span>
      <div class="bar"><div class="fill" style="width:${pct}%"></div></div>
    </div>
    <div class="button-grid vote-grid">${voteGrid}</div>
    ${pendingVote ? voteConfirmBar() : ""}
  `;
  return `<article class="scene-card vote-card ${alive ? "" : "ghost-card"}">
    ${sceneHead("⚖️", `Day ${publicState.day}`, "The Vote", PHASE_SUB[publicState.phase] || "The town decides.")}
    <div class="scene-body">${body}</div>
  </article>`;
}

function overCard() {
  const winners = new Set(publicState.winners || []);
  const sorted = [...publicState.players].sort((a, b) => (winners.has(b.id) ? 1 : 0) - (winners.has(a.id) ? 1 : 0));
  const rows = sorted.map(p => `
    <tr class="${winners.has(p.id) ? "winner-row" : ""}">
      <td>${escapeHtml(p.name)}${p.id === playerId ? " (you)" : ""}</td>
      <td>${p.conductor ? "🎤 Conductor" : escapeHtml(p.role || "?")}</td>
      <td>${escapeHtml(p.faction || "?")}</td>
      <td>${winners.has(p.id) ? "🏆 Won" : "Lost"}</td>
      <td>${p.objective_complete ? "✅" : "—"}</td>
    </tr>
  `).join("");
  const controls = isHost()
    ? `<button id="playAgainBtn" class="primary">🔁 Rematch</button>`
    : `<p class="muted">The host can start a rematch — you'll vote ready in the lobby.</p>`;
  const body = `
    <div class="results-table">
      <table>
        <thead><tr><th>Player</th><th>Role</th><th>Faction</th><th>Result</th><th>Objective</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="over-actions">
      ${controls}
      <button id="leaveGameBtn">🚪 Leave</button>
      <a class="nav-link" href="/leaderboard">📊 Leaderboard</a>
      <a class="nav-link" href="/history">📜 Match History</a>
    </div>
  `;
  return `<article class="scene-card over-card">
    ${sceneHead("🏆", "Game over", `${publicState.winning_faction || "Nobody"} wins!`, "All roles are revealed. Check the full leaderboard for lifetime stats.")}
    <div class="scene-body">${body}</div>
  </article>`;
}

function wireScene(scene, { night, voting }) {
  scene.querySelectorAll("[data-target]").forEach(btn => {
    btn.onclick = () => {
      btn.classList.add("chosen");
      socket.emit("submit_action", { code, player_id: playerId, action: currentActionName(), target_id: btn.dataset.target });
    };
  });
  scene.querySelectorAll("[data-vote]").forEach(btn => {
    btn.onclick = () => {
      const target = (publicState?.players || []).find(p => p.id === btn.dataset.vote);
      pendingVote = { id: btn.dataset.vote, name: target ? target.name : "this player" };
      MafiaSound.vote();
      renderScene();
    };
  });
  const confirmBtn = scene.querySelector("#confirmVoteBtn");
  if (confirmBtn) {
    confirmBtn.onclick = () => {
      if (!pendingVote) return;
      const targetId = pendingVote.id;
      pendingVote = null;
      socket.emit("cast_vote", { code, player_id: playerId, target_id: targetId });
    };
  }
  const cancelBtn = scene.querySelector("#cancelVoteBtn");
  if (cancelBtn) cancelBtn.onclick = () => {
    pendingVote = null;
    renderScene();
  };
  const playAgain = scene.querySelector("#playAgainBtn");
  if (playAgain) playAgain.onclick = () => socket.emit("play_again", { code, player_id: playerId });
  const leave = scene.querySelector("#leaveGameBtn");
  if (leave) {
    leave.onclick = () => {
      socket.emit("leave_game", { code, player_id: playerId });
      location.href = "/";
    };
  }
  void night;
  void voting;
}

function currentActionName() {
  return actionNameFor(privateState?.role);
}

function renderPublic() {
  renderScene();
  const banner = $("eventBanner");
  const details = publicState.event_details || [];
  if (publicState.event) {
    banner.hidden = false;
    banner.innerHTML = details.length
      ? details.map(d => `<strong>${escapeHtml(d.name)}</strong>${d.description ? ` — ${escapeHtml(d.description)}` : ""}`).join("")
      : escapeHtml(publicState.event);
  } else {
    banner.hidden = true;
  }
  const gameOver = publicState.phase === "GAME_OVER";
  $("debugBtn").hidden = !(isHost() && publicState.settings?.debug_mode && !gameOver);
  const aliveNow = new Set(publicState.players.filter(p => p.alive).map(p => p.id));
  const newlyDead = new Set();
  if (prevAliveIds) {
    for (const p of publicState.players) {
      if (prevAliveIds.has(p.id) && !aliveNow.has(p.id)) newlyDead.add(p.id);
    }
    if (newlyDead.size) MafiaSound.death();
  }
  prevAliveIds = aliveNow;
  $("players").innerHTML = publicState.players.map(p => `
    <li class="${p.alive ? "" : "dead"} ${newlyDead.has(p.id) ? "just-died" : ""}">
      <span class="avatar">${escapeHtml(initials(p.name))}</span>
      <span class="p-name">${escapeHtml(p.name)}${p.host ? " · host" : ""}${p.id === playerId ? " (you)" : ""}${p.bot ? " · bot" : ""}</span>
      <em>${[p.conductor ? "conductor" : p.alive ? (p.silenced ? "silenced" : "alive") : "dead", p.connected ? "" : "offline", gameOver && p.role ? p.role : ""].filter(Boolean).join(" / ")}</em>
    </li>
  `).join("");
  const showNight = isHost() && NIGHT_PHASES.has(publicState.phase);
  const showDay = isHost() && DAY_PHASES.has(publicState.phase);
  $("resolveNightBtn").hidden = !showNight;
  $("resolveVotesBtn").hidden = !showDay;
  $("endGameBtn").hidden = gameOver || !isHost();
  $("resolveNightBtn").onclick = () => socket.emit("resolve_night", { code, player_id: playerId });
  $("resolveVotesBtn").onclick = () => socket.emit("resolve_votes", { code, player_id: playerId });
  $("endGameBtn").onclick = () => socket.emit("end_game", { code, player_id: playerId });
  applyPanelState();
  applySectionState();
}

function renderPrivate() {
  if (!privateState) return;
  const role = privateState.role;
  if (role) {
    const flipped = window.__lastRoleKey !== role.key;
    if (flipped) {
      MafiaSound.role();
      // Privacy: the role card hides itself again on every new deal.
      uiState.sections.role = false;
      localStorage.setItem(`mafia:${code}:section:role`, "0");
    }
    window.__lastRoleKey = role.key;
    const sigil = ROLE_SIGILS[role.key] || "❔";
    const factionClass = FACTION_CLASSES[role.faction] || "";
    $("roleCard").innerHTML = `
      <article class="role-card-inner ${factionClass} ${flipped ? "card-flip" : ""}">
        <p class="eyebrow">Your Role</p>
        <div class="role-sigil">${sigil}</div>
        <h2>${role.name}</h2>
        <strong>${role.faction}</strong>
        <p>${role.description}</p>
        <p>${role.ability}</p>
        ${privateState.marked ? '<p class="marked-notice">🌘 You are marked tonight. Keep your guard up.</p>' : ""}
        ${privateState.known_allies.length ? `<h3>Known allies</h3><p>${privateState.known_allies.map(a => `${escapeHtml(a.name)} (${escapeHtml(a.role)})`).join(", ")}</p>` : ""}
        ${privateState.objective ? `<h3>Secret Objective</h3><p>${privateState.objective}</p>` : ""}
      </article>`;
  } else if (privateState?.seat_conductor) {
    $("roleCard").innerHTML = `
      <article class="role-card-inner">
        <p class="eyebrow">Your Role</p>
        <div class="role-sigil">🎤</div>
        <h2>Conductor</h2>
        <strong>Host</strong>
        <p>You are not a player this game. Resolve phases, watch the events, and keep the table moving — the story belongs to the seats.</p>
      </article>`;
  } else {
    $("roleCard").innerHTML = `<p>Waiting for role assignment.</p>`;
  }
  $("journalTab").innerHTML = (privateState.journal || []).map(entry => `<p>${escapeHtml(entry)}</p>`).join("") || "<p>No private entries yet.</p>";
  $("lastWill").value = privateState.last_will || "";
  $("privateNotes").value = privateState.private_notes || "";
  applyLastWillAvailability();
  renderSuspicion();
  renderFeed();
}

function renderFeed() {
  const root = $("feed");
  if (!root) return;
  const items = privateState?.feed || [];
  root.innerHTML = items.map(item => {
    const isCycle = item.icon === "moon" || item.icon === "sun";
    const tag = [item.night ? `N${item.night}` : "", item.day ? `D${item.day}` : ""].filter(Boolean).join(" ");
    return `
      <div class="feed-item ${isCycle ? "feed-cycle" : ""} ${item.icon === "skull" ? "feed-death" : ""} ${item.kind === "personal" ? "feed-personal" : ""}">
        <span class="feed-icon">${FEED_ICONS[item.icon] || "•"}</span>
        <span class="feed-tag">${tag}</span>
        <span class="feed-text">${escapeHtml(item.text)}</span>
      </div>`;
  }).join("") || `<p class="muted">The story of your game will appear here.</p>`;
  root.scrollTop = 0;
}

function initials(name) {
  return String(name || "?").trim().split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();
}

function syncChatFromState() {
  chatLog = { ghost: [] };
  for (const entry of privateState?.chat || []) {
    if (!privateState.alive) chatLog.ghost.push(entry);
  }
  activeChannel = "ghost";
  renderChatTabs();
  renderChat();
  $("chatPanel").hidden = Boolean(privateState?.alive);
  $("whisperBox").hidden = !privateState?.can_whisper;
}

function availableChannels() {
  return privateState && !privateState.alive ? ["ghost"] : [];
}

function renderChatTabs() {
  const tabs = $("chatTabs");
  if (!tabs) return;
  tabs.innerHTML = availableChannels().map(ch => `
    <button type="button" class="chat-tab ${ch === activeChannel ? "active" : ""}" data-channel="${ch}">${CHAT_TABS[ch] || ch}</button>
  `).join("");
  tabs.querySelectorAll(".chat-tab").forEach(btn => {
    btn.onclick = () => {
      activeChannel = btn.dataset.channel;
      renderChatTabs();
      renderChat();
    };
  });
}

function renderChat() {
  const root = $("chatMessages");
  if (!root) return;
  const messages = chatLog[activeChannel] || [];
  root.innerHTML = messages.map(m => `
    <div class="chat-msg ${m.anonymous ? "chat-anon" : ""} ${m.sender_id === playerId ? "chat-mine" : ""}">
      <span class="chat-name">${m.anonymous ? "👻 A ghost whispers" : escapeHtml(m.name)}</span>
      <span class="chat-text">${escapeHtml(m.text)}</span>
    </div>
  `).join("") || `<p class="muted">No messages yet. ${activeChannel === "day" ? "Talk strategy, lies, and alibis." : ""}</p>`;
  root.scrollTop = root.scrollHeight;
}

function wireChat() {
  const form = $("chatForm");
  if (!form) return;
  form.onsubmit = (event) => {
    event.preventDefault();
    const input = $("chatInput");
    const text = input.value.trim();
    if (!text) return;
    socket.emit("send_chat", { code, player_id: playerId, text, channel: activeChannel });
    input.value = "";
  };
  const whisperBtn = $("whisperBtn");
  if (whisperBtn) {
    whisperBtn.onclick = () => {
      const input = $("whisperInput");
      const text = input.value.trim();
      if (!text) return;
      socket.emit("send_whisper", { code, player_id: playerId, text });
      input.value = "";
    };
  }
  const debugBtn = $("debugBtn");
  if (debugBtn) debugBtn.onclick = () => socket.emit("request_debug", { code, player_id: playerId });
  const debugClose = $("debugClose");
  if (debugClose) debugClose.onclick = () => ($("debugOverlay").hidden = true);
}

let countdownInterval = null;

function tickCountdown() {
  const el = $("countdown");
  if (!el) return;
  const endsAt = publicState?.phase_ends_at;
  if (!endsAt || publicState?.phase === "GAME_OVER") {
    el.hidden = true;
    if (countdownInterval) { clearInterval(countdownInterval); countdownInterval = null; }
    return;
  }
  el.hidden = false;
  const render = () => {
    const remaining = (new Date(endsAt).getTime() - Date.now()) / 1000;
    el.classList.toggle("urgent", remaining > 0 && remaining <= 10);
    if (remaining <= 0) {
      el.textContent = "Resolving...";
      return;
    }
    const minutes = Math.floor(remaining / 60);
    const seconds = Math.floor(remaining % 60);
    el.textContent = `⏳ ${minutes}:${String(seconds).padStart(2, "0")} until the phase resolves automatically`;
  };
  render();
  if (countdownInterval) clearInterval(countdownInterval);
  countdownInterval = setInterval(() => {
    if (!publicState?.phase_ends_at) { clearInterval(countdownInterval); countdownInterval = null; el.hidden = true; return; }
    render();
  }, 1000);
}

function renderSuspicion() {
  const root = $("suspicion");
  const panel = $("suspicionPanel");
  const body = $("suspicionBody");
  const toggle = $("toggleSuspicionBtn");
  const enabled = Boolean(publicState?.settings?.personal_suspicion);
  if (!root || !panel || !body || !toggle) return;
  if (!enabled) {
    panel.hidden = true;
    root.innerHTML = "";
    return;
  }
  panel.hidden = false;
  body.hidden = !uiState.suspicionOpen;
  toggle.textContent = uiState.suspicionOpen ? "Hide Suspicion" : "Show Suspicion";
  if (!uiState.suspicionOpen || !privateState?.suspicion) {
    root.innerHTML = "";
    return;
  }
  const names = Object.fromEntries((publicState?.players || []).map(p => [p.id, p.name]));
  root.innerHTML = Object.entries(privateState.suspicion).map(([id, value]) => `
    <label>${escapeHtml(names[id] || id)}<input type="range" min="0" max="100" value="${value}" data-suspicion="${id}"><span>${value}%</span></label>
  `).join("");
  root.querySelectorAll("input").forEach(input => {
    input.onchange = () => {
      if (!publicState?.settings?.personal_suspicion) return;
      socket.emit("update_suspicion", { code, player_id: playerId, target_id: input.dataset.suspicion, value: input.value });
    };
  });
}

function wirePanelControls() {
  const togglePlayers = $("togglePlayersBtn");
  const togglePrivate = $("togglePrivateBtn");
  const toggleSuspicion = $("toggleSuspicionBtn");
  if (togglePlayers) {
    togglePlayers.onclick = () => {
      uiState.playersOpen = !uiState.playersOpen;
      localStorage.setItem(`mafia:${code}:playersOpen`, uiState.playersOpen ? "1" : "0");
      applyPanelState();
    };
  }
  if (togglePrivate) {
    togglePrivate.onclick = () => {
      uiState.privateOpen = !uiState.privateOpen;
      localStorage.setItem(`mafia:${code}:privateOpen`, uiState.privateOpen ? "1" : "0");
      applyPanelState();
    };
  }
  if (toggleSuspicion) {
    toggleSuspicion.onclick = () => {
      uiState.suspicionOpen = !uiState.suspicionOpen;
      localStorage.setItem(`mafia:${code}:suspicionOpen`, uiState.suspicionOpen ? "1" : "0");
      renderSuspicion();
    };
  }
  document.querySelectorAll("[data-toggle-section]").forEach(button => {
    button.onclick = () => {
      const section = button.dataset.toggleSection;
      uiState.sections[section] = !uiState.sections[section];
      localStorage.setItem(`mafia:${code}:section:${section}`, uiState.sections[section] ? "1" : "0");
      applySectionState();
    };
  });
  document.querySelectorAll("[data-close-panel]").forEach(button => {
    button.onclick = () => {
      if (button.dataset.closePanel === "players") {
        uiState.playersOpen = false;
        localStorage.setItem(`mafia:${code}:playersOpen`, "0");
      }
      if (button.dataset.closePanel === "private") {
        uiState.privateOpen = false;
        localStorage.setItem(`mafia:${code}:privateOpen`, "0");
      }
      applyPanelState();
    };
  });
}

function applyPanelState() {
  const playersPanel = document.querySelector(".players-panel");
  const privatePanel = document.querySelector(".private-panel");
  if (playersPanel) playersPanel.classList.toggle("is-hidden", !uiState.playersOpen);
  if (privatePanel) privatePanel.classList.toggle("is-hidden", !uiState.privateOpen);
  if ($("togglePlayersBtn")) $("togglePlayersBtn").textContent = uiState.playersOpen ? "Hide Players" : "Players";
  if ($("togglePrivateBtn")) $("togglePrivateBtn").textContent = uiState.privateOpen ? "Hide Private" : "Private";
  document.body.classList.toggle("private-open", uiState.privateOpen);
  document.body.classList.toggle("players-open", uiState.playersOpen);
}

function applyLastWillAvailability() {
  const willSection = $("willSection");
  const enabled = Boolean(publicState?.settings?.last_will);
  if (!willSection) return;
  willSection.hidden = !enabled;
  if (!enabled) {
    uiState.sections.will = false;
    localStorage.setItem(`mafia:${code}:section:will`, "0");
  }
  applySectionState();
}

function applySectionState() {
  const sections = {
    role: $("roleBody"),
    journal: $("journalBody"),
    feed: $("feedBody"),
    will: $("willBody"),
    notes: $("notesBody"),
  };
  Object.entries(sections).forEach(([name, body]) => {
    if (!body) return;
    body.hidden = !uiState.sections[name];
    const button = document.querySelector(`[data-toggle-section="${name}"]`);
    if (button) {
      const label = name === "will" ? "Last Will" : name === "feed" ? "Chronicle" : name.charAt(0).toUpperCase() + name.slice(1);
      button.textContent = `${uiState.sections[name] ? "Hide" : "Show"} ${label}`;
      button.classList.toggle("active", uiState.sections[name]);
    }
  });
}

$("saveWill").onclick = () => socket.emit("update_last_will", { code, player_id: playerId, text: $("lastWill").value });
$("saveNotes").onclick = () => socket.emit("update_notes", { code, player_id: playerId, text: $("privateNotes").value });
wireChat();

socket.on("game_state", state => { publicState = state; renderPublic(); tickCountdown(); });
socket.on("private_state", state => {
  privateState = state;
  renderPrivate();
  renderScene();
  renderFeed();
  syncChatFromState();
});
socket.on("debug_state", payload => {
  $("debugPre").textContent = JSON.stringify(payload, null, 2);
  $("debugOverlay").hidden = false;
});
socket.on("chat_message", entry => {
  if (entry.anonymous) {
    toast(`👻 A ghost whispers: ${entry.text}`);
    return;
  }
  if (chatLog[entry.channel]) {
    chatLog[entry.channel].push(entry);
    if (entry.channel === activeChannel) renderChat();
  }
});
socket.on("night_result", result => {
  const names = Object.fromEntries((publicState?.players || []).map(p => [p.id, p.name]));
  const who = result.deaths.map(id => names[id] || id).join(", ");
  if (result.deaths.length) MafiaSound.death();
  toast(who ? `Dawn breaks. Lost overnight: ${who}.` : "Dawn breaks. Everyone survived the night.");
});
socket.on("vote_result", result => {
  if (result.eliminated) MafiaSound.death();
  else MafiaSound.vote();
  toast(result.tie ? "The vote is tied. Nobody died." : result.eliminated ? `${result.eliminated} was voted out.` : "Vote resolved.");
});
socket.on("game_reset", data => { location.href = data.url; });
socket.on("game_left", data => { location.href = data.url; });
socket.on("error_message", data => toast(data.message));

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[ch]));
}

const soundBtn = $("soundBtn");
if (soundBtn) {
  soundBtn.textContent = MafiaSound.enabled() ? "🔊" : "🔇";
  soundBtn.onclick = () => {
    soundBtn.textContent = MafiaSound.toggle() ? "🔊" : "🔇";
  };
}
