# Developer Guide

## Project layout

```text
app.py                 Flask and Flask-SocketIO startup
config.py              Environment-backed Flask configuration
game/                  Authoritative state, roles, events, actions, voting, and wins
models/                SQLAlchemy models for profiles and completed matches
routes/                HTTP pages for rooms, games, profiles, and history
sockets/               Real-time handlers, session checks, and persistence hook
static/css/            Responsive game styles
static/js/             Lobby, game, profile, journal, and sound clients
templates/             Jinja pages
tests/                 Game logic, persistence, and Socket.IO regression checks
docs/                  Player and developer guides
```

## Request and game flow

`app.py` creates the Flask app, initializes SQLAlchemy, registers page blueprints, and registers lobby and game socket handlers on a shared Socket.IO server. The HTTP routes return templates. Room creation, joining, gameplay, timers, chat, and ready checks use Socket.IO.

`game/engine.py` owns room lifecycle and game rules. The browser sends player intent; the engine validates phases, roles, targets, host authority, votes, deaths, conversions, and wins. `game/events.py` applies the event pool; `game/roles.py` defines roles and role decks; `game/voting.py` resolves ballots; `game/win_conditions.py` evaluates faction outcomes.

Each active room is held in the process-local `game.engine.rooms` dictionary. `sockets/game.py` emits a public state to the room and a private state to each player's socket. `Player.public()` must not contain private roles, suspicion, reconnect secrets, or private event state.

## Socket identity and reconnects

Creating or joining a room issues a random reconnect token. The client stores it in local storage; the server stores only its SHA-256 digest on the player object. On page refresh, `watch_room` or `enter_game` checks the token and binds the new socket ID to that seat. All player-initiated socket handlers call `require_player_session` to ensure the supplied player ID belongs to the sender's socket. Host checks remain separate engine checks.

Do not add raw tokens to public state, event broadcasts, logs, or database records. Do not remove socket-session checks when adding handlers. A player's public ID is not an authentication credential.

## Database and match history

SQLite is the default database at `instance/mafia.db`. `db.create_all()` creates tables during app startup. The app records completed matches, game players, actions, votes, events, journals, notes, last wills, objectives, player profiles, role statistics, and achievements through `sockets/events.py`.

Active rooms are not checkpointed. A server restart loses active matches. Completed records remain in SQLite. The repository `.gitignore` excludes local SQLite databases, virtual environments, Python caches, and `.env` files.

## Configuration

- `SECRET_KEY`: Flask session/signing key. Set a unique secret outside local development.
- `DATABASE_URL`: SQLAlchemy database URI. Defaults to SQLite.

Dependencies and versions are pinned in `requirements.txt`. Eventlet is the configured Socket.IO async mode when installed; the app falls back to threading if Eventlet is unavailable.

## Run and verify

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Run the project checks with either command:

```powershell
python -m unittest discover -s tests -v
python -m pytest -q
```

Tests cover role decks and actions, faction wins, random-event rules, small tables, bot completion, rematches, ready checks, chat privacy, marked-player privacy, persistence, Socket.IO identity, reconnects, kicking, and a socket-driven game start/night advance.

## Extension notes

- Put new rule validation in the engine; do not trust client visibility or disabled buttons.
- Add every new private player field to `private_state()` only for its intended owner. Keep it out of `Player.public()`.
- Add new random events to the labels, descriptions, enabled-event defaults, engine effect handling, and tests.
- Add a test for phase validity, permission checks, and edge cases whenever a new socket action is added.
- Use `escapeHtml()` for player-controlled text inserted into client-side `innerHTML`.
- Production hosting needs durable active-room storage, an appropriate multi-worker Socket.IO message queue, production server settings, authentication for persistent profiles, and authenticated administrator access.
