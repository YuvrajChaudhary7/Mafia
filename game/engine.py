from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import random
import secrets
from typing import Any

from .events import EVENT_LABELS, apply_event_start, choose_events, event_details
from .roles import ROLES, build_role_deck, detective_result, faction_for
from .state import Phase, Player, Room, new_player_id, new_room_code
from .voting import public_vote_payload, resolve_vote
from .win_conditions import evaluate_win


rooms: dict[str, Room] = {}
NIGHT_ACTION_PHASES = {
    Phase.RANDOM_EVENT,
    Phase.MAFIA_PHASE,
    Phase.DOCTOR_1_PHASE,
    Phase.DOCTOR_2_PHASE,
    Phase.DETECTIVE_PHASE,
    Phase.TRACKER_PHASE,
    Phase.VAMPIRE_PHASE,
    Phase.SILENCER_PHASE,
}


class MafiaEngine:
    def __init__(self, room_store: dict[str, Room] | None = None, rng=random):
        self.rooms = room_store if room_store is not None else rooms
        self.rng = rng

    def create_room(self, name: str, sid: str | None, *, include_token: bool = False):
        clean_name = name.strip() if isinstance(name, str) else ""
        if not clean_name:
            raise ValueError("Enter a display name.")
        if len(clean_name) > 24:
            raise ValueError("Display names must be 24 characters or fewer.")
        code = new_room_code(set(self.rooms))
        room = Room(code=code)
        player = Player(id=new_player_id(), name=clean_name, sid=sid, host=True)
        token = self._issue_reconnect_token(player) if include_token else None
        room.players[player.id] = player
        self.rooms[code] = room
        room.log("room", f"{player.name} created room {code}", actor=player.id)
        return (room, player, token) if include_token else (room, player)

    def join_room(self, code: str, name: str, sid: str | None, *, include_token: bool = False):
        code = code.strip().upper()
        if code not in self.rooms:
            raise ValueError("Room not found.")
        room = self.rooms[code]
        clean_name = name.strip() if isinstance(name, str) else ""
        if room.phase != Phase.LOBBY:
            raise ValueError("This game has already started.")
        if not clean_name:
            raise ValueError("Enter a display name.")
        if len(clean_name) > 24:
            raise ValueError("Display names must be 24 characters or fewer.")
        if len(room.players) >= int(room.settings["max_players"]):
            raise ValueError("Room is full.")
        if any(p.name.lower() == clean_name.lower() for p in room.players.values()):
            raise ValueError("That name is already taken in this room.")
        player = Player(id=new_player_id(), name=clean_name, sid=sid)
        token = self._issue_reconnect_token(player) if include_token else None
        room.players[player.id] = player
        room.log("room", f"{player.name} joined", actor=player.id)
        return (room, player, token) if include_token else (room, player)

    @staticmethod
    def _issue_reconnect_token(player: Player) -> str:
        token = secrets.token_urlsafe(32)
        player.reconnect_token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return token

    def reconnect(self, code: str, player_id: str, sid: str, token: str) -> Room | None:
        room = self.rooms.get(code.upper())
        if not room or player_id not in room.players:
            return None
        player = room.players[player_id]
        if not token or not player.reconnect_token_hash:
            return None
        candidate_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(candidate_hash, player.reconnect_token_hash):
            return None
        player.sid = sid
        player.connected = True
        player.disconnected_at = None
        room.log("room", f"{player.name} reconnected", actor=player.id)
        return room

    def disconnect_sid(self, sid: str) -> Room | None:
        for room in self.rooms.values():
            for player in room.players.values():
                if player.sid == sid:
                    player.connected = False
                    player.disconnected_at = datetime.now(timezone.utc).isoformat()
                    room.log("room", f"{player.name} disconnected", actor=player.id)
                    return room
        return None

    def leave_room(self, code: str, player_id: str) -> Room | None:
        room = self.rooms.get(code.upper())
        if not room or player_id not in room.players:
            return None
        player = room.players[player_id]
        if room.phase == Phase.LOBBY:
            del room.players[player_id]
            room.log("room", f"{player.name} left", actor=player_id)
            if room.players and player.host:
                next_host = next(iter(room.players.values()))
                next_host.host = True
            if not room.players:
                del self.rooms[room.code]
                return None
        else:
            player.connected = False
            room.log("room", f"{player.name} left during game; seat held", actor=player_id)
        return room

    def kick_player(self, room: Room, host_id: str, target_id: str) -> None:
        self._require_host(room, host_id)
        if room.phase != Phase.LOBBY:
            raise ValueError("Players can only be kicked before the game starts.")
        if target_id not in room.players:
            raise ValueError("Player not found.")
        if target_id == host_id:
            raise ValueError("Host cannot kick themselves.")
        kicked = room.players.pop(target_id)
        room.log("admin", f"{kicked.name} was kicked from the lobby", actor=host_id, target=target_id)

    def update_settings(self, room: Room, player_id: str, patch: dict[str, Any]) -> None:
        self._require_host(room, player_id)
        if room.phase != Phase.LOBBY:
            raise ValueError("Settings are locked after the game starts.")
        for key, value in patch.items():
            if key == "enabled_events" and isinstance(value, dict):
                room.settings["enabled_events"].update({k: bool(v) for k, v in value.items() if k in room.settings["enabled_events"]})
            elif key in room.settings and key != "enabled_events":
                room.settings[key] = self._validated_setting(room, key, value)
        room.log("settings", "Host updated settings", actor=player_id)

    def fill_with_bots(self, room: Room, host_id: str) -> list[Player]:
        self._require_host(room, host_id)
        if room.phase != Phase.LOBBY:
            raise ValueError("Bots can only be added before the game starts.")
        target_count = max(5, int(room.settings["min_players"]))
        if not room.settings.get("host_plays", True):
            target_count += 1  # the conducting host does not occupy a seat
        if len(room.players) >= target_count:
            raise ValueError("The room already has enough players to start.")
        bot_names = [
            "Aman",
            "Priya",
            "Rahul",
            "Yash",
            "Nisha",
            "Kabir",
            "Meera",
            "Dev",
            "Tara",
            "Ishan",
            "Zoya",
            "Rohan",
            "Anika",
            "Veer",
            "Sara",
        ]
        used = {p.name.lower() for p in room.players.values()}
        added = []
        for base_name in bot_names:
            if len(room.players) >= target_count:
                break
            name = base_name
            suffix = 2
            while name.lower() in used:
                name = f"{base_name} {suffix}"
                suffix += 1
            bot = Player(id=new_player_id(), name=name, sid=None, connected=False, is_bot=True, ready=True)
            room.players[bot.id] = bot
            used.add(name.lower())
            added.append(bot)
        room.log("admin", f"Host added {len(added)} bot test players", actor=host_id)
        return added

    def start_game(self, room: Room, player_id: str) -> None:
        self._require_host(room, player_id)
        if room.phase != Phase.LOBBY:
            raise ValueError("A game can only start from the lobby.")
        host = next((p for p in room.players.values() if p.host), None)
        conductor = host if (host and not room.settings.get("host_plays", True)) else None
        seat_players = [p for p in room.players.values() if p is not conductor]
        if len(seat_players) < 5:
            raise ValueError("At least 5 player seats are required to start (with Host Plays off, the host is not a seat). Use Fill with bots to test alone.")
        if len(seat_players) < int(room.settings["min_players"]):
            raise ValueError(f"Need at least {room.settings['min_players']} player seats.")
        if conductor:
            conductor.conductor = True
            conductor.alive = False
        deck = build_role_deck(len(seat_players))
        self.rng.shuffle(deck)
        room.phase = Phase.ROLE_ASSIGNMENT
        room.log("phase", "Roles are being dealt")
        for player, role_key in zip(seat_players, deck):
            player.role = role_key
            player.faction = faction_for(role_key)
            player.objective = self._objective_for(role_key) if room.settings.get("hidden_objectives") else None
            player.suspicion = {pid: 50 for pid in room.players if pid != player.id}
            player.journal.append(f"Your role is {ROLES[role_key].name}.")
        room.phase = Phase.NIGHT_START
        room.started_at = datetime.now(timezone.utc).isoformat()
        room.night = 1
        room.log("game", "Game started")
        self.start_night(room)

    def start_night(self, room: Room) -> None:
        room.phase = Phase.RANDOM_EVENT
        room.current_event = None
        room.event_details = []
        for player in room.players.values():
            player.marked = False
        room.active_events = choose_events(room, self.rng)
        self._feed_all(room, "moon", f"Night {room.night} begins. Close your eyes.")
        if room.active_events:
            room.current_event = ", ".join(EVENT_LABELS[e] for e in room.active_events)
            room.event_details = event_details(room.active_events)
            room.log("random_event", f"Events: {room.current_event}")
            self._feed_all(room, "storm", f"Strange omens: {room.current_event}.")
        apply_event_start(room, self.rng)
        self._arm_phase(room, Phase.MAFIA_PHASE, room.settings.get("night_duration", 45))
        room.actions = {}
        room.votes = {}
        room.deaths_this_cycle = []
        for p in room.players.values():
            p.silenced = False
        self._maybe_role_steal(room)

    def _arm_phase(self, room: Room, phase: Phase, seconds: Any) -> None:
        room.phase = phase
        if not room.settings.get("timers_enabled", True):
            room.phase_deadline = None
            return
        try:
            seconds = int(seconds)
        except (TypeError, ValueError):
            seconds = 0
        if seconds > 0:
            room.phase_deadline = (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()
        else:
            room.phase_deadline = None

    def start_voting(self, room: Room) -> None:
        if room.phase != Phase.DISCUSSION:
            raise ValueError("Voting can only start from the discussion.")
        room.log("phase", "Voting has opened")
        self._arm_phase(room, Phase.VOTING, room.settings.get("voting_duration", 45))

    def submit_action(self, room: Room, actor_id: str, action: str, target_id: str) -> None:
        if room.phase not in NIGHT_ACTION_PHASES:
            raise ValueError("Night actions are only available during the night.")
        actor = self._living_player(room, actor_id)
        target = self._living_player(room, target_id)
        if actor.id == target.id and action != "protect":
            raise ValueError("Choose another player.")
        stolen = actor_has_temporary(room, actor.id, action)
        if action == "mafia_kill":
            if actor.role not in {"godfather", "mafia"} and not stolen:
                raise ValueError("Only Mafia can choose the Mafia kill.")
            if target.faction == "Mafia":
                raise ValueError("The Mafia never turn the gun on their own.")
            room.actions.setdefault("mafia", {})[actor.id] = target.id
            for other in room.players.values():
                if other.id != actor.id and other.faction == "Mafia":
                    other.feed.append({"icon": "vote", "text": f"{actor.name} nominated {target.name} for tonight's Mafia kill.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        elif action == "protect":
            if actor.role != "doctor" and not stolen:
                raise ValueError("Only Doctors can protect.")
            if target.id == actor.id and actor.self_save_used:
                raise ValueError("You already used your one self-save.")
            if target.id == actor.last_protected:
                raise ValueError("Doctors cannot protect the same player on consecutive nights.")
            room.actions.setdefault("doctor", {})[actor.id] = target.id
            if target.id == actor.id:
                actor.self_save_used = True
            actor.last_protected = target.id
            actor.journal.append(f"Night {room.night}: Protection action accepted for {target.name}.")
        elif action == "investigate":
            if actor.role != "detective" and not stolen:
                raise ValueError("Only the Detective can investigate.")
            room.actions.setdefault("detective", {})[actor.id] = target.id
        elif action == "track":
            if actor.role != "tracker" and not stolen:
                raise ValueError("Only the Tracker can track.")
            room.actions.setdefault("tracker", {})[actor.id] = target.id
        elif action == "convert":
            if actor.faction != "Vampire" and not stolen:
                raise ValueError("Only Vampires can convert.")
            if target.faction == "Vampire":
                raise ValueError("Target is already a Vampire.")
            room.actions.setdefault("vampire", {})[actor.id] = target.id
            for other in room.players.values():
                if other.id != actor.id and other.faction == "Vampire":
                    other.feed.append({"icon": "fang", "text": f"{actor.name} nominated {target.name} for tonight's conversion.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        elif action == "silence":
            if actor.role != "silencer" and not stolen:
                raise ValueError("Only the Silencer can silence.")
            if target.id == actor.last_silenced:
                raise ValueError("Silencer cannot target the same player on consecutive nights.")
            room.actions.setdefault("silencer", {})[actor.id] = target.id
            actor.last_silenced = target.id
        else:
            raise ValueError("Unknown action.")
        actor.feed.append({"icon": "check", "text": f"Your {action.replace('_', ' ')} on {target.name} is locked in.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        room.action_history.append({"night": room.night, "phase": room.phase.value, "actor_id": actor.id, "target_id": target.id, "action": action})
        room.log("action", f"{actor.name} submitted {action}", actor=actor.id, target=target.id)

    def _auto_seat_players(self, room: Room) -> list[Player]:
        """Seats played by the bot driver. With Host Plays off the host is a
        conductor, not a seat, so they never appear here."""
        return [p for p in room.living if p.is_bot]

    def bot_night_actions(self, room: Room) -> None:
        """Auto-submit plausible night actions for living bot players who have not acted."""
        role_to_action = {
            "godfather": "mafia_kill",
            "mafia": "mafia_kill",
            "doctor": "protect",
            "detective": "investigate",
            "tracker": "track",
            "silencer": "silence",
            "original_vampire": "convert",
            "vampire": "convert",
        }
        already = {aid for acts in room.actions.values() for aid in acts}
        for bot in [p for p in self._auto_seat_players(room) if p.id not in already]:
            stolen_action = room.actions.get("temporary", {}).get(bot.id)
            action = role_to_action.get(bot.role) or stolen_action
            if not action:
                continue
            for target in self._shuffled(room, self._bot_action_targets(room, bot)):
                try:
                    self.submit_action(room, bot.id, action, target.id)
                    break
                except ValueError:
                    continue

    def _bot_action_targets(self, room: Room, bot: Player) -> list[Player]:
        living = room.living
        if bot.faction == "Mafia":
            return [p for p in living if p.faction != "Mafia"]
        if bot.faction == "Vampire":
            return [p for p in living if p.faction != "Vampire"]
        # Town power roles avoid wasting actions on known-ally guesses being impossible; random living works.
        return [p for p in living if p.id != bot.id]

    def bot_votes(self, room: Room) -> None:
        """Auto-cast votes for auto-played seats that have not voted; bots avoid voting their own faction."""
        for bot in [p for p in self._auto_seat_players(room) if p.id not in room.votes]:
            targets = [p for p in room.living if p.id != bot.id and p.faction != bot.faction]
            if not targets:
                targets = [p for p in room.living if p.id != bot.id]
            if targets:
                self.cast_vote(room, bot.id, self.rng.choice(targets).id)

    def _shuffled(self, room: Room, players: list[Player]) -> list[Player]:
        ordered = list(players)
        self.rng.shuffle(ordered)
        return ordered

    def resolve_night(self, room: Room) -> dict[str, Any]:
        if room.phase not in NIGHT_ACTION_PHASES:
            raise ValueError("Night can only be resolved during the night.")
        self.bot_night_actions(room)
        room.phase = Phase.NIGHT_RESOLUTION
        room.phase_deadline = None
        visits = self._collect_visits(room)
        protected = set(room.actions.get("doctor", {}).values())
        safe_target = room.actions.get("event", {}).get("safe_target")
        mafia_target = self._shared_target(room.actions.get("mafia", {}))
        vampire_target = self._shared_target(room.actions.get("vampire", {}))
        killed: list[str] = []
        protected_success: list[str] = []

        if mafia_target:
            if mafia_target not in protected and mafia_target != safe_target:
                killed.append(mafia_target)
                for actor_id in room.actions.get("mafia", {}):
                    room.players[actor_id].stats["kills"] += 1
            else:
                protected_success.append(mafia_target)

        poison_deaths = []
        for p in room.living:
            if p.poisoned_at_night is not None and room.night > p.poisoned_at_night:
                if p.id in protected:
                    p.poisoned_at_night = None
                    protected_success.append(p.id)
                    p.journal.append(f"Night {room.night}: Protection cured your poison.")
                else:
                    poison_deaths.append(p.id)
        killed.extend(pid for pid in poison_deaths if pid not in killed)

        for pid in killed:
            player = room.players[pid]
            player.alive = False
            player.stats["deaths"] += 1
            room.deaths_this_cycle.append({"player_id": pid, "cause": "night", "role": player.role})
            room.log("death", f"{player.name} died at night", target=pid)
            reveal = f" Their role was {ROLES[player.role].name}." if room.settings.get("role_reveal") else ""
            will = f" Last will: {player.last_will}" if room.settings.get("last_will") and player.last_will else ""
            self._feed_all(room, "skull", f"{player.name} was found dead at dawn.{reveal}{will}")

        if vampire_target and vampire_target not in killed and room.players[vampire_target].alive:
            target = room.players[vampire_target]
            target.role = "vampire"
            target.faction = "Vampire"
            target.journal.append(f"Night {room.night}: You became a Vampire.")
            target.feed.append({"icon": "fang", "text": "You have become a Vampire. The town must never know.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
            for vampire in [p for p in room.living if p.faction == "Vampire"]:
                vampire.journal.append(f"Night {room.night}: {target.name} joined the Vampire faction.")
            for actor_id in room.actions.get("vampire", {}):
                room.players[actor_id].stats["vampire_conversions"] += 1
            room.log("conversion", f"{target.name} became a Vampire", target=vampire_target)

        for actor_id, target_id in room.actions.get("detective", {}).items():
            actor = room.players.get(actor_id)
            target = room.players.get(target_id)
            if actor and actor.alive and target:
                result = detective_result(target.role, mirror="mirror" in room.active_events, blackout="blackout" in room.active_events)
                actor.journal.append(f"Night {room.night}: Investigation Result: {target.name} = {result}.")
                actor.feed.append({"icon": "search", "text": f"Investigation: {target.name} is {result}.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
                if result in {"Mafia", "Vampire"}:
                    actor.stats["successful_investigations"] += 1
                room.log("investigation", f"{target.name} returned {result}", actor=actor_id, target=target_id)

        for actor_id, target_id in room.actions.get("tracker", {}).items():
            actor = room.players.get(actor_id)
            target = room.players.get(target_id)
            if actor and actor.alive and target:
                clue = self._tracker_clue(room, target, visits)
                actor.journal.append(f"Night {room.night}: {clue}")
                actor.feed.append({"icon": "eye", "text": clue, "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
                room.log("tracking", clue, actor=actor_id, target=target_id)

        for actor_id, target_id in room.actions.get("silencer", {}).items():
            actor = room.players.get(actor_id)
            target = room.players.get(target_id)
            if actor and actor.alive and target and target.alive:
                target.silenced = True
                target.journal.append(f"Day {room.day + 1}: You are silenced. You may vote, but cannot speak.")
                target.feed.append({"icon": "mute", "text": "You are silenced for the coming day. You may vote, but cannot speak.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
                room.log("silence", f"{target.name} was silenced", actor=actor_id, target=target_id)

        for pid in protected_success:
            if pid in room.players:
                room.players[pid].journal.append(f"Night {room.night}: You survived an attack or poison.")
                room.players[pid].feed.append({"icon": "shield", "text": "You survived an attack or poison tonight.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        for doctor_id, target_id in room.actions.get("doctor", {}).items():
            if target_id in protected_success:
                room.players[doctor_id].stats["successful_protections"] += 1
                doctor = room.players[doctor_id]
                doctor.feed.append({"icon": "shield", "text": f"Your protection saved {room.players[target_id].name}.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})

        result = {"deaths": killed, "conversions": [vampire_target] if vampire_target and vampire_target not in killed else [], "protected": protected_success}
        win = self.check_win(room, "night")
        if not win:
            self.start_day(room)
        return {**result, "win": win}

    def start_day(self, room: Room) -> None:
        self._arm_phase(room, Phase.DISCUSSION, room.settings.get("discussion_duration", 120))
        room.day += 1
        room.log("phase", f"Day {room.day} started")
        self._feed_all(room, "sun", f"Day {room.day} begins. Discuss, then vote to eliminate.")
        if "silent_day" in room.active_events:
            room.log("random_event", "The day begins in silence.")
            self._feed_all(room, "storm", "The day begins in eerie silence.")

    def cast_vote(self, room: Room, voter_id: str, target_id: str) -> None:
        voter = self._living_player(room, voter_id)
        target = self._living_player(room, target_id)
        if room.phase not in {Phase.DISCUSSION, Phase.VOTING}:
            raise ValueError("Voting is only available during the day.")
        if room.phase == Phase.DISCUSSION:
            self._arm_phase(room, Phase.VOTING, room.settings.get("voting_duration", 45))
        if not room.settings.get("secret_voting"):
            self._feed_all(room, "vote", f"{voter.name} voted against {target.name}.")
        else:
            voter.feed.append({"icon": "vote", "text": f"You secretly voted against {target.name}.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        room.votes[voter.id] = target.id
        room.vote_history.append({"day": room.day, "voter_id": voter.id, "target_id": target.id, "secret": bool(room.settings.get("secret_voting"))})
        room.log("vote", f"{voter.name} voted", actor=voter.id, target=target.id)

    def resolve_votes(self, room: Room) -> dict[str, Any]:
        if room.phase not in {Phase.DISCUSSION, Phase.VOTING}:
            raise ValueError("Votes can only be resolved during the day.")
        self.bot_votes(room)
        room.phase = Phase.VOTE_RESOLUTION
        room.phase_deadline = None
        result = resolve_vote(room)
        if result["tie"]:
            self._feed_all(room, "vote", "The vote is tied. Nobody was eliminated.")
        elif result["eliminated"]:
            eliminated = room.players[result["eliminated"]]
            reveal = f" Their role was {ROLES[eliminated.role].name}." if room.settings.get("role_reveal") else ""
            self._feed_all(room, "skull", f"{eliminated.name} was voted out by the town.{reveal}")
        payload = public_vote_payload(room, result)
        win = self.check_win(room, "vote")
        if not win:
            room.night += 1
            self.start_night(room)
        payload["win"] = win
        return payload

    def check_win(self, room: Room, death_cause: str | None = None) -> dict | None:
        win = evaluate_win(room, death_cause)
        if not win:
            return None
        room.phase = Phase.GAME_OVER
        room.phase_deadline = None
        room.winning_faction = win["faction"]
        room.winners = win["winners"]
        room.ended_at = datetime.now(timezone.utc).isoformat()
        for player in room.players.values():
            player.objective_complete = self._objective_completed(player, room)
        room.log("win", win["reason"])
        self._feed_all(room, "trophy", f"{win['faction']} wins! {win['reason']}")
        return win

    def _feed_all(self, room: Room, icon: str, text: str, kind: str = "public") -> None:
        for player in room.players.values():
            player.feed.append({"icon": icon, "text": text, "night": room.night, "day": room.day, "phase": room.phase.value, "kind": kind})

    def public_state(self, room: Room) -> dict[str, Any]:
        players = [p.public() for p in room.players.values()]
        if room.phase == Phase.GAME_OVER:
            for item in players:
                entry = room.players[item["id"]]
                role = entry.role
                item["role"] = ROLES[role].name if role else None
                item["faction"] = entry.faction
                item["objective_complete"] = entry.objective_complete
        return {
            "code": room.code,
            "phase": room.phase.value,
            "night": room.night,
            "day": room.day,
            "players": players,
            "settings": room.settings,
            "event": room.current_event,
            "winners": room.winners,
            "winning_faction": room.winning_faction,
            "death_announcements": self._death_announcements(room),
            "votes_cast": len(room.votes),
            "living_count": len(room.living),
            "phase_ends_at": room.phase_deadline,
            "event_details": room.event_details,
        }

    def private_state(self, room: Room, player_id: str) -> dict[str, Any]:
        player = room.players[player_id]
        if not player.alive and not player.conductor and not room.settings.get("ghost_mode", True):
            # Ghost Mode disabled: eliminated players get a locked death screen
            # instead of continuing to spectate the match.
            role = ROLES.get(player.role) if player.role else None
            return {
                "player_id": player.id,
                "name": player.name,
                "alive": False,
                "ghost_locked": True,
                "role": None if not role else {
                    "key": role.key, "name": role.name, "faction": role.faction,
                    "description": role.description, "ability": role.ability, "action": role.action,
                },
                "known_allies": [],
                "objective": player.objective,
                "objective_complete": player.objective_complete,
                "marked": player.marked,
                "journal": player.journal[-50:],
                "last_will": player.last_will,
                "private_notes": player.private_notes,
                "suspicion": {},
                "silenced": player.silenced,
                "chat": [],
                "feed": [],
                "faction_channel": None,
                "can_whisper": False,
                "pending_action": None,
                "stolen_action": None,
            }
        role = ROLES.get(player.role) if player.role else None
        known = []
        if player.faction == "Mafia":
            known = [{"name": p.name, "role": ROLES[p.role].name} for p in room.players.values() if p.faction == "Mafia"]
        elif player.faction == "Vampire":
            known = [{"name": p.name, "role": ROLES[p.role].name} for p in room.players.values() if p.faction == "Vampire"]
        pending = None
        if room.phase not in {Phase.LOBBY, Phase.GAME_OVER}:
            for kind in ("mafia", "doctor", "detective", "tracker", "vampire", "silencer"):
                acts = room.actions.get(kind, {})
                if player.id in acts:
                    target = room.players.get(acts[player.id])
                    if target:
                        pending = {"kind": kind, "target": target.name}
                    break
        faction_kind = {"Mafia": "mafia", "Vampire": "vampire"}.get(player.faction)
        nominations = []
        if faction_kind:
            acts = room.actions.get(faction_kind, {})
            nominations = [
                {"voter": room.players[aid].name, "target": room.players[tid].name}
                for aid, tid in acts.items()
                if aid in room.players and tid in room.players
            ]
        # Living players receive no chat; they only ever see anonymous ghost
        # whispers (delivered as toasts by the client). Ghosts get their channel
        # plus the whisper history.
        visible_chat = [
            c for c in room.chat
            if (c["channel"] == "ghost" and not player.alive)
            or c.get("anonymous")
        ]
        return {
            "player_id": player.id,
            "name": player.name,
            "pending_action": pending,
            "stolen_action": room.actions.get("temporary", {}).get(player.id),
            "chat": visible_chat[-100:],
            "faction_nominations": nominations,
            "seat_conductor": player.conductor,
            "feed": list(reversed(player.feed[-120:])),
            "can_whisper": (not player.alive) and "ghost_whisper" in room.active_events and not player.whisper_used,
            "role": None if not role else {
                "key": role.key,
                "name": role.name,
                "faction": role.faction,
                "description": role.description,
                "ability": role.ability,
                "action": role.action,
            },
            "known_allies": known,
            "objective": player.objective,
            "objective_complete": player.objective_complete,
            "marked": player.marked,
            "journal": player.journal[-50:],
            "last_will": player.last_will,
            "private_notes": player.private_notes,
            "suspicion": player.suspicion,
            "alive": player.alive,
            "silenced": player.silenced,
        }

    def update_last_will(self, room: Room, player_id: str, text: str) -> None:
        player = room.players[player_id]
        if not player.alive:
            raise ValueError("Dead players cannot edit Last Will.")
        player.last_will = text[:2000]
        room.log("last_will", "Last Will updated", actor=player_id)

    def update_notes(self, room: Room, player_id: str, text: str) -> None:
        room.players[player_id].private_notes = text[:4000]

    def update_suspicion(self, room: Room, player_id: str, target_id: str, value: int) -> None:
        if not room.settings.get("personal_suspicion"):
            raise ValueError("Suspicion board is disabled.")
        if target_id not in room.players or target_id == player_id:
            raise ValueError("Invalid suspicion target.")
        room.players[player_id].suspicion[target_id] = max(0, min(100, int(value)))

    def send_chat(self, room: Room, player_id: str, text: str, channel: str = "ghost") -> dict[str, Any]:
        player = room.players.get(player_id)
        if not player:
            raise ValueError("Player not found.")
        clean = (text or "").strip()[:500]
        if not clean:
            raise ValueError("Message is empty.")
        if channel != "ghost":
            raise ValueError("Chat is disabled for living players — coordinate face to face. Only ghosts have a channel.")
        if player.alive:
            raise ValueError("Only ghosts may use the ghost channel.")
        entry = {
            "channel": "ghost",
            "sender_id": player.id,
            "name": player.name,
            "text": clean,
            "night": room.night,
            "day": room.day,
            "ts": datetime.now(timezone.utc).isoformat(),
            "anonymous": False,
        }
        room.chat.append(entry)
        del room.chat[:-200]
        room.log("chat", f"{player.name} spoke in the ghost channel", actor=player.id)
        return entry

    def send_ghost_whisper(self, room: Room, player_id: str, text: str) -> dict[str, Any]:
        player = room.players.get(player_id)
        if not player:
            raise ValueError("Player not found.")
        if player.alive or player.conductor:
            raise ValueError("Only ghosts may send whispers.")
        if "ghost_whisper" not in room.active_events:
            raise ValueError("The spirits are quiet tonight.")
        if player.whisper_used:
            raise ValueError("You already sent your whisper this game.")
        clean = (text or "").strip()[:500]
        if not clean:
            raise ValueError("Message is empty.")
        entry = {
            "channel": "day",
            "sender_id": None,
            "name": "Ghost",
            "text": clean,
            "night": room.night,
            "day": room.day,
            "ts": datetime.now(timezone.utc).isoformat(),
            "anonymous": True,
        }
        player.whisper_used = True
        room.chat.append(entry)
        del room.chat[:-200]
        room.log("ghost_whisper", "A ghost whispered to the living", actor=player.id)
        return entry

    def debug_state(self, room: Room, player_id: str) -> dict[str, Any]:
        self._require_host(room, player_id)
        if not room.settings.get("debug_mode"):
            raise ValueError("Debug mode is disabled in settings.")
        names = {pid: p.name for pid, p in room.players.items()}
        actions = {}
        for kind, acts in room.actions.items():
            actions[kind] = {names.get(a, a): names.get(t, t) for a, t in acts.items()}
        return {
            "code": room.code,
            "phase": room.phase.value,
            "night": room.night,
            "day": room.day,
            "phase_ends_at": room.phase_deadline,
            "active_events": sorted(room.active_events),
            "players": [
                {
                    "name": p.name,
                    "role": p.role,
                    "faction": p.faction,
                    "alive": p.alive,
                    "connected": p.connected,
                    "silenced": p.silenced,
                    "marked": p.marked,
                    "poisoned_at_night": p.poisoned_at_night,
                    "self_save_used": p.self_save_used,
                }
                for p in room.players.values()
            ],
            "actions": actions,
            "votes": {names.get(v, v): names.get(t, t) for v, t in room.votes.items()},
            "vote_counts": {names.get(pid, pid): count for pid, count in Counter(room.votes.values()).items()},
            "deaths_this_cycle": [names.get(d["player_id"], d["player_id"]) for d in room.deaths_this_cycle],
            "win_check": evaluate_win(room),
        }

    def end_game(self, room: Room, player_id: str) -> None:
        self._require_host(room, player_id)
        room.phase = Phase.GAME_OVER
        room.phase_deadline = None
        room.winning_faction = "Host Ended"
        room.ended_at = datetime.now(timezone.utc).isoformat()
        for player in room.players.values():
            player.objective_complete = self._objective_completed(player, room)
        room.log("admin", "Host ended the game", actor=player_id)

    def reset_to_lobby(self, room: Room, player_id: str) -> None:
        self._require_host(room, player_id)
        if room.phase != Phase.GAME_OVER:
            raise ValueError("The game is not over yet.")
        for player in room.players.values():
            player.role = None
            player.faction = None
            player.alive = True
            player.silenced = False
            player.poisoned_at_night = None
            player.marked = False
            player.self_save_used = False
            player.last_protected = None
            player.last_silenced = None
            player.objective = None
            player.objective_complete = False
            player.last_will = ""
            player.private_notes = ""
            player.suspicion = {}
            player.journal = []
            player.feed = []
            player.stats = {
                "kills": 0,
                "deaths": 0,
                "votes_received": 0,
                "successful_investigations": 0,
                "successful_protections": 0,
                "vampire_conversions": 0,
                "jester_wins": 0,
            }
        room.phase = Phase.LOBBY
        room.night = 0
        room.day = 0
        room.current_event = None
        room.active_events = set()
        room.actions = {}
        room.votes = {}
        room.action_history = []
        room.vote_history = []
        room.deaths_this_cycle = []
        room.winners = []
        room.winning_faction = None
        room.history = []
        room.started_at = None
        room.ended_at = None
        room.chat = []
        room.event_details = []
        room.phase_deadline = None
        room._persisted = False
        room._timer_token = None
        for player in room.players.values():
            player.ready = bool(player.is_bot)
            player.whisper_used = False
            player.conductor = False
        room.log("room", "Host returned the room to the lobby")

    def set_ready(self, room: Room, player_id: str, ready: bool) -> None:
        if player_id not in room.players:
            raise ValueError("Player not found.")
        if room.phase != Phase.LOBBY:
            raise ValueError("Ready is only checked in the lobby.")
        room.players[player_id].ready = bool(ready)
        room.log("room", f"{room.players[player_id].name} is {'ready' if ready else 'not ready'}", actor=player_id)

    def all_humans_ready(self, room: Room) -> bool:
        humans = [p for p in room.players.values() if not p.is_bot]
        return bool(humans) and all(p.ready for p in humans)

    def _shared_target(self, actions: dict[str, str]) -> str | None:
        if not actions:
            return None
        counts = Counter(actions.values())
        highest = max(counts.values())
        leaders = [pid for pid, count in counts.items() if count == highest]
        return self.rng.choice(leaders)

    def _collect_visits(self, room: Room) -> dict[str, str]:
        visits = {}
        for kind in ["mafia", "doctor", "detective", "tracker", "vampire", "silencer"]:
            for actor_id, target_id in room.actions.get(kind, {}).items():
                visits[actor_id] = target_id
        return visits

    def _tracker_clue(self, room: Room, target: Player, visits: dict[str, str]) -> str:
        if "blackout" in room.active_events or "fog" in room.active_events:
            return "No useful tracking information."
        target_visit = visits.get(target.id)
        if "blood_trail" in room.active_events and target.id in [d["player_id"] for d in room.deaths_this_cycle]:
            return "Someone visited the victim."
        if not target_visit:
            return f"{target.name} visited nobody."
        visited_name = room.players[target_visit].name
        if "masked" in room.active_events:
            return f"Someone visited {visited_name}."
        return f"{target.name} visited {visited_name}."

    def _death_announcements(self, room: Room) -> list[dict[str, str]]:
        announcements = []
        for death in room.deaths_this_cycle:
            player = room.players[death["player_id"]]
            item = {"name": player.name, "cause": death["cause"]}
            if room.settings.get("role_reveal"):
                item["role"] = ROLES[player.role].name
            if room.settings.get("last_will") and player.last_will:
                item["last_will"] = player.last_will
            announcements.append(item)
        return announcements

    def _objective_for(self, role_key: str) -> str:
        objectives = {
            "detective": "Successfully identify a Mafia or Vampire threat.",
            "doctor": "Successfully prevent two attacks or poison deaths.",
            "godfather": "Win while avoiding a Mafia investigation result.",
            "mafia": "Help Mafia reach voting control.",
            "original_vampire": "Be alive when all living players are Vampires.",
            "vampire": "Help convert three players.",
            "jester": "Get yourself eliminated through Day voting.",
            "tracker": "Record three useful movement clues.",
            "silencer": "Silence three different players.",
            "citizen": "Survive until five or fewer players remain.",
        }
        return objectives.get(role_key, "Help your faction win.")

    def _objective_completed(self, player: Player, room: Room) -> bool:
        if not player.objective:
            return False
        if player.id in room.winners:
            return True
        if player.role == "jester" and player.stats["jester_wins"]:
            return True
        if player.role == "doctor" and player.stats["successful_protections"] >= 2:
            return True
        if player.role in {"original_vampire", "vampire"} and player.stats["vampire_conversions"] >= 3:
            return True
        return False

    def _require_host(self, room: Room, player_id: str) -> None:
        if player_id not in room.players or not room.players[player_id].host:
            raise ValueError("Only the host can do that.")

    def _validated_setting(self, room: Room, key: str, value: Any) -> Any:
        number_fields = {
            "min_players": (5, int(room.settings["max_players"])),
            "max_players": (max(5, len(room.players), int(room.settings["min_players"])), 16),
            "night_duration": (10, 600),
            "discussion_duration": (10, 900),
            "voting_duration": (10, 300),
        }
        if key in number_fields:
            low, high = number_fields[key]
            try:
                parsed = int(value)
            except (TypeError, ValueError):
                parsed = low
            return max(low, min(high, parsed))
        if isinstance(room.settings.get(key), bool):
            return bool(value)
        return value

    def _living_player(self, room: Room, player_id: str) -> Player:
        if player_id not in room.players:
            raise ValueError("Player not found.")
        player = room.players[player_id]
        if player.conductor:
            raise ValueError("You are conducting this game — only players can take actions.")
        if not player.alive:
            raise ValueError("Dead players cannot do that.")
        return player

    def _maybe_role_steal(self, room: Room) -> None:
        room.actions.setdefault("temporary", {})
        if not room.settings.get("role_stealing") or self.rng.random() > 0.015:
            return
        living = room.living
        donors = [p for p in living if ROLES[p.role].action]
        if len(living) < 2 or not donors:
            return
        donor = self.rng.choice(donors)
        recipients = [p for p in living if p.id != donor.id]
        recipient = self.rng.choice(recipients)
        room.actions["temporary"][recipient.id] = ROLES[donor.role].action
        recipient.journal.append(f"Night {room.night}: Rare Role Stealing lets you copy {ROLES[donor.role].name}'s ability tonight.")
        recipient.feed.append({"icon": "check", "text": f"Rare Role Stealing: you may use {ROLES[donor.role].name}'s ability tonight.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        room.log("role_steal", f"{recipient.name} temporarily copied {ROLES[donor.role].name}", actor=donor.id, target=recipient.id)


def actor_has_temporary(room: Room, actor_id: str, action: str) -> bool:
    return room.actions.get("temporary", {}).get(actor_id) == action
