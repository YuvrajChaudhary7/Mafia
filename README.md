Play online: [mafia-table-game-yuvraj.onrender.com](https://mafia-table-game-yuvraj.onrender.com). The free service may take about a minute to wake after inactivity.

# Mafia

Mafia is a browser-based multiplayer social-deduction game built with Flask, Flask-SocketIO, SQLite, SQLAlchemy, Jinja templates, and plain HTML/CSS/JavaScript.

The server is authoritative. Clients only submit intents such as joining a room, choosing a night target, voting, or updating private notes. Roles, factions, action resolution, votes, deaths, conversions, win checks, private journals, and match history are owned by the Python engine.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

If your machine uses the Windows launcher instead of `python`, replace `python` with `py`.

## Run

```bash
python app.py
```

Open `http://localhost:5000`, enter a display name, create a room, and share the room code. Other players join with the same code. For solo testing, the host can click **Fill with bots** in the lobby and then start the game.

## Online Play

The [`render.yaml`](render.yaml) Blueprint configures a free Render web service with WebSocket support. GitHub Actions can trigger its deploy hook after updates to `main`.

To enable automatic deployment, create the Render service from this Blueprint, copy its deploy hook URL, then add it in GitHub under **Settings → Secrets and variables → Actions** as `RENDER_DEPLOY_HOOK_URL`. Add the Actions variable `RENDER_DEPLOY_ENABLED` with the value `true`. Keep the hook URL in the secret; do not commit it. The service's public `onrender.com` URL is shown in the Render dashboard after its first successful deploy.

The free service can sleep after 15 minutes without traffic, so its first visit after a quiet period may take about a minute to wake. This version keeps active rooms in server memory and uses SQLite on temporary storage; active matches and stored statistics reset when the service restarts or sleeps.

## Screenshots

These real captures follow a complete local match from the lobby through the night, discussion, vote, and final result.

<p align="center">
  <img src="screenshots/01-lobby.png" alt="Lobby with player seats and host game settings" width="49%">
  <img src="screenshots/02-night.png" alt="Night phase with the host resolving the Mafia action" width="49%">
</p>
<p align="center">
  <img src="screenshots/03-dawn-discussion.png" alt="Day discussion phase and dawn report" width="49%">
  <img src="screenshots/04-voting.png" alt="Day vote in progress with player choices" width="49%">
</p>
<p align="center">
  <img src="screenshots/05-game-over.png" alt="Town victory and final role results table" width="70%">
</p>

## Guides

- [Player guide](docs/USER_GUIDE.md): setup, lobby controls, roles, phases, events, results, and troubleshooting.
- [Developer guide](docs/DEVELOPER_GUIDE.md): project structure, server flow, storage, configuration, and verification.

## Test

```bash
python -m unittest discover -s tests
```

Tests can also be run with `.venv\Scripts\python.exe -m unittest discover -s tests` on Windows.

## Implemented Features

- Real-time room creation, joining, lobby player list, host assignment, host bot-fill for local testing, kicking, leaving, and disconnect seat holding.
- Socket actions are bound to the connected player session. Private reconnect tokens let a player restore a seat after refreshing, while another socket cannot impersonate them by copying the public player ID.
- Small-table support: games start at 5 player seats with 1 Mafia, 1 Doctor, 1 Detective, 1 Tracker and 1 Citizen. Silencer joins at 6, Original Vampire at 7, a second Doctor at 8; from 9 players the full role set (Godfather, Jester included) is dealt and Citizens fill the rest. Mafia can never target their own faction with the kill. Both Mafia (and likewise all Vampires) see each other's live nominations in their night card — the most-nominated target is the one who dies or is converted, so factions pick the same player together.
- "Host plays" toggle: on by default. When the host turns it off, the host is not a seat at all — no role, not targetable, not counted in win conditions. They exist purely as the game conductor: watching, resolving phases, using debug tools, and ending or restarting matches.
- Host-only settings for player limits, timers, secret voting, role reveal, random events, suspicion, hidden objectives, Last Will, ghost mode, and role stealing.
- Random role assignment with Godfather, Mafia, two Doctors, Detective, Tracker, Silencer, Original Vampire, Jester, and Citizens filling extra seats.
- Private role cards and faction knowledge for Mafia and Vampires only.
- Explicit phase/state model and deterministic server-side action resolution.
- Mafia shared single kill, Doctor protection restrictions, Detective results with Godfather false identity, Tracker movement clues, Silencer, Vampire shared single conversion, poison, Safe Night, Fog, Blackout, Masked Night, Blood Trail, Antidote, Mirror, Silent Day, Marked Player, Chaos Night, and rare temporary role stealing.
- Secret and public voting modes, tie handling, role reveal toggle, Last Will reveal, Ghost Mode waiting state, private journals, private notes, and personal suspicion boards.
- Win checks for Mafia, Town, Vampire, and Jester.
- SQLite models for profiles, games, game players, actions, votes, events, journals, notes, last wills, objectives, statistics, achievements, and leaderboards.
- Completed-game persistence hook that records authoritative match history and updates persistent player stats.
- Bot players: host bot-fill seats are auto-played. Bots submit plausible night actions (Mafia kills, Doctor protects, investigations, conversions, etc.) and day votes automatically at resolution time, so a host can test the full game loop solo.
- Chat is for ghosts only: eliminated players get a private ghosts-only channel to talk among themselves. Living players coordinate face to face. Ghost Whisper still lets each dead player send one anonymous message to the living per game, delivered to them as a popup toast. The Silencer mutes a player's votes-ability narration and the Silent Day event remains as flavor; neither affects a text chat anymore.
- Server-side phase timers (toggleable per room via the host's "Auto phase timers" setting): nights auto-resolve after `night_duration`, discussion auto-flips to voting after `discussion_duration`, and voting auto-resolves after `voting_duration`, with a visible client countdown. With timers off, phases advance only through the host's resolve buttons. Host buttons always take precedence.
- Ready-check rematches: after a game, the host can return everyone to the lobby, players click Ready, and the next game starts automatically once all humans are ready (bots auto-ready).
- Game-over results table showing every player's role, faction, and outcome, with links to the leaderboard and match history.
- AFK handling: hosts can configure an AFK timeout; disconnected players whose seat is abandoned for the configured time are converted to bots so the game keeps moving.
- Leaderboard categories (overall wins, win rate with a 10-game minimum, best Mafia/Godfather/Vampire/Detective/Doctor/Jester, and fun stats like most kills or longest streak) with click-to-sort tables, plus role history and achievement badges on profile pages.
- Host-only debug overlay (requires the Debug Mode setting) exposing full hidden state: roles, actions, targets, votes, events, and the current win evaluation.
- Synthesized sound effects (no asset files): night wind, morning bells, death stingers, vote clicks, accusation stings, role-reveal chime, and a victory fanfare, with a speaker toggle in the top bar.
- Animated role cards with faction-colored sigils and a flip-in reveal, shake-and-fade death animations in the player list, vote/accuse button feedback, a pulsing final-ten-seconds countdown, and confetti with a fanfare on victory.
- Per-game action log and vote log persisted to the database, plus automatic achievement awards (all nine, including Big Brain and Master of Deception) based on lifetime statistics.
- Match history pages at `/history` and `/history/<id>` listing completed games, outcomes, and player roles.
- Responsive dark UI for desktop and mobile browsers.

## Core Assumptions

- Games require at least 5 players; the tiered deck above fills seats toward the full 9-role master set. Mafia wins at voting parity with non-Mafia players, per the spec's recommendation (safe again now that small tables deal a single Mafia).
- Server timers drive phase resolution using the configured durations; the host's resolve buttons remain available for manual advancement and take precedence.
- The two Doctors act in separate named phases but actions are collected simultaneously; the protection rules make resolution order irrelevant, and neither Doctor ever learns about the other.
- Chat is intentionally unavailable to living players; accusations and day/night text coordination happen outside the app. The ghost channel and one anonymous Ghost Whisper per dead player are the only in-app communication.
- The private role card is hidden by default and re-hides itself every time a new role is dealt; a player must click Show Role to reveal it.
- The lobby settings panel is read-only for non-hosts (the server always rejected their changes; the UI now disables the controls too and says so).
- Votes require a confirmation step: picking a player shows an "Eliminate X?" bar with Confirm/Cancel before anything is sent.
- Eliminated players keep their Chronicle: it continues recording public game events (deaths, votes, phase changes, omens) alongside their own entries from when they were alive. Only the Ghost Mode OFF lock hides it entirely.
- The event banner shows each active random event's name plus a plain-language description of exactly what it does tonight.
- Silent Day has no mechanical effect in this build because living players have no text chat to silence; it remains in the event pool as an announced flavor event.
- Ghost Mode ON (default) lets eliminated players keep spectating with their own history and a ghosts-only chat. Ghost Mode OFF locks eliminated players out of the match behind a death screen that reveals only their own role and result.
- Mirror Night is weighted to roughly one-fifth the probability of other events, matching the spec's "very rare" requirement.
- Jester victory ends the game in this version, matching the spec's recommended first-version behavior.
- Doctor protection prevents Mafia kills and poison death, but does not stop Vampire conversion.
- If Mafia kills and Vampires convert the same target in one night, the target dies and does not remain converted.
- Marked Player is private informational state in this version.
- Marked Player is visible only to the selected player and expires when the next night begins.
- Disconnects keep seats. After the configured AFK timeout (host setting, default 10 minutes, 0 disables), an abandoned seat is converted to a bot so the match can finish.
- Silent Day blocks day chat during the discussion phase; speaking reopens when voting starts.
- Rare Role Stealing copies one ability for a single night; the recipient may use it exactly like its owner for that night, including Mafia kills, protections, tracking, silencing, conversions, and investigations.
- Master of Deception uses a documented approximation: it is awarded for a win where fewer than half of the other players held a private suspicion of 70+ toward the winner.
- Debug mode is off by default and its inspection overlay is host-only. Production deployments should add authentication before exposing it.

## Architecture

```text
app.py                  Flask app factory and Socket.IO bootstrap
config.py               Runtime configuration
game/                   Authoritative game logic
models/                 SQLAlchemy persistence models
routes/                 HTTP pages
sockets/                Real-time lobby/game events
templates/              Jinja pages
static/css/style.css    Responsive game UI
static/js/*.js          Browser Socket.IO clients
tests/                  Critical game-logic tests
```

Key engine files:

- `game/engine.py` owns rooms, player lifecycle, actions, night resolution, voting, win checks, and private/public state snapshots.
- `game/roles.py` defines roles, factions, role decks, and Detective result rules.
- `game/events.py` defines random event selection and start-of-night event effects.
- `game/voting.py` resolves public or secret voting and tie rules.
- `game/win_conditions.py` evaluates Mafia, Town, Vampire, and Jester wins.
- `game/rules.py` documents conflict-resolution priority.

## Future Deployment

For production, move in-memory active rooms to Redis or a database-backed room store, use PostgreSQL, configure a real Socket.IO message queue, add authenticated admin/debug access, and run behind a production WSGI/Socket.IO server. The data model is intentionally split into profiles, games, actions, history, objectives, achievements, and statistics to make that migration straightforward.
