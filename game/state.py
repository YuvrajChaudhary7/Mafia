from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
import secrets


class Phase(StrEnum):
    LOBBY = "LOBBY"
    ROLE_ASSIGNMENT = "ROLE_ASSIGNMENT"
    NIGHT_START = "NIGHT_START"
    RANDOM_EVENT = "RANDOM_EVENT"
    MAFIA_PHASE = "MAFIA_PHASE"
    DOCTOR_1_PHASE = "DOCTOR_1_PHASE"
    DOCTOR_2_PHASE = "DOCTOR_2_PHASE"
    DETECTIVE_PHASE = "DETECTIVE_PHASE"
    TRACKER_PHASE = "TRACKER_PHASE"
    VAMPIRE_PHASE = "VAMPIRE_PHASE"
    SILENCER_PHASE = "SILENCER_PHASE"
    NIGHT_RESOLUTION = "NIGHT_RESOLUTION"
    DEATH_PROCESSING = "DEATH_PROCESSING"
    WIN_CHECK = "WIN_CHECK"
    DAY_START = "DAY_START"
    DISCUSSION = "DISCUSSION"
    VOTING = "VOTING"
    VOTE_RESOLUTION = "VOTE_RESOLUTION"
    GAME_OVER = "GAME_OVER"


PHASE_ORDER = [
    Phase.NIGHT_START,
    Phase.RANDOM_EVENT,
    Phase.MAFIA_PHASE,
    Phase.DOCTOR_1_PHASE,
    Phase.DOCTOR_2_PHASE,
    Phase.DETECTIVE_PHASE,
    Phase.TRACKER_PHASE,
    Phase.VAMPIRE_PHASE,
    Phase.SILENCER_PHASE,
    Phase.NIGHT_RESOLUTION,
    Phase.DEATH_PROCESSING,
    Phase.WIN_CHECK,
    Phase.DAY_START,
    Phase.DISCUSSION,
    Phase.VOTING,
    Phase.VOTE_RESOLUTION,
    Phase.DEATH_PROCESSING,
    Phase.WIN_CHECK,
]


DEFAULT_SETTINGS = {
    "min_players": 5,
    "max_players": 16,
    "night_duration": 45,
    "discussion_duration": 120,
    "voting_duration": 45,
    "secret_voting": False,
    "role_reveal": True,
    "random_events": True,
    "personal_suspicion": True,
    "hidden_objectives": True,
    "last_will": True,
    "ghost_mode": True,
    "role_stealing": False,
    "debug_mode": False,
    "timers_enabled": True,
    "host_plays": True,
    "afk_timeout_minutes": 10,
    "enabled_events": {
        "blackout": True,
        "poison": True,
        "fog": True,
        "safe": True,
        "blood_trail": True,
        "ghost_whisper": True,
        "masked": True,
        "antidote": True,
        "mirror": True,
        "silent_day": True,
        "marked": True,
        "chaos": True,
    },
}


@dataclass
class Player:
    id: str
    name: str
    sid: str | None
    reconnect_token_hash: str | None = field(default=None, repr=False)
    host: bool = False
    is_bot: bool = False
    ready: bool = False
    conductor: bool = False
    whisper_used: bool = False
    disconnected_at: str | None = None
    role: str | None = None
    faction: str | None = None
    alive: bool = True
    connected: bool = True
    silenced: bool = False
    poisoned_at_night: int | None = None
    marked: bool = False
    self_save_used: bool = False
    last_protected: str | None = None
    last_silenced: str | None = None
    objective: str | None = None
    objective_complete: bool = False
    last_will: str = ""
    private_notes: str = ""
    suspicion: dict[str, int] = field(default_factory=dict)
    journal: list[str] = field(default_factory=list)
    feed: list[dict[str, Any]] = field(default_factory=list)
    achievements: set[str] = field(default_factory=set)
    stats: dict[str, int] = field(default_factory=lambda: {
        "kills": 0,
        "deaths": 0,
        "votes_received": 0,
        "successful_investigations": 0,
        "successful_protections": 0,
        "vampire_conversions": 0,
        "jester_wins": 0,
    })

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "host": self.host,
            "ready": self.ready,
            "conductor": self.conductor,
            "alive": self.alive,
            "connected": self.connected,
            "silenced": self.silenced,
            "bot": self.is_bot,
        }


@dataclass
class GameLogEntry:
    event_type: str
    phase: str
    night: int
    day: int
    actor: str | None
    target: str | None
    result: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class Room:
    code: str
    players: dict[str, Player] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=lambda: {
        **DEFAULT_SETTINGS,
        "enabled_events": DEFAULT_SETTINGS["enabled_events"].copy(),
    })
    phase: Phase = Phase.LOBBY
    night: int = 0
    day: int = 0
    current_event: str | None = None
    active_events: set[str] = field(default_factory=set)
    actions: dict[str, dict[str, str]] = field(default_factory=dict)
    votes: dict[str, str] = field(default_factory=dict)
    action_history: list[dict[str, Any]] = field(default_factory=list)
    vote_history: list[dict[str, Any]] = field(default_factory=list)
    chat: list[dict[str, Any]] = field(default_factory=list)
    event_details: list[dict[str, str]] = field(default_factory=list)
    phase_deadline: str | None = None
    deaths_this_cycle: list[dict[str, Any]] = field(default_factory=list)
    winners: list[str] = field(default_factory=list)
    winning_faction: str | None = None
    history: list[GameLogEntry] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    ended_at: str | None = None

    @property
    def living(self) -> list[Player]:
        return [p for p in self.players.values() if p.alive]

    @property
    def dead(self) -> list[Player]:
        return [p for p in self.players.values() if not p.alive]

    def log(self, event_type: str, result: str, actor: str | None = None, target: str | None = None) -> None:
        self.history.append(GameLogEntry(event_type, self.phase.value, self.night, self.day, actor, target, result))


def new_player_id() -> str:
    return secrets.token_hex(8)


def new_room_code(existing: set[str]) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        code = "".join(secrets.choice(alphabet) for _ in range(5))
        if code not in existing:
            return code
