from datetime import datetime, timezone

from flask import request
from flask_socketio import emit, join_room

from game.engine import MafiaEngine, rooms
from sockets.auth import require_player_session
from sockets.events import persist_completed_game


engine = MafiaEngine(rooms)

NIGHT_ACTION_PHASE_VALUES = {"RANDOM_EVENT", "MAFIA_PHASE", "DOCTOR_1_PHASE", "DOCTOR_2_PHASE", "DETECTIVE_PHASE", "TRACKER_PHASE", "VAMPIRE_PHASE", "SILENCER_PHASE"}


def register_game_sockets(socketio):
    def emit_full_state(room):
        public = engine.public_state(room)
        socketio.emit("game_state", public, to=room.code)
        for player in room.players.values():
            if player.sid:
                socketio.emit("private_state", engine.private_state(room, player.id), to=player.sid)
        schedule_phase_timer(room)

    def persist_if_over(room):
        if room.phase.value == "GAME_OVER" and not getattr(room, "_persisted", False):
            persist_completed_game(room)
            room._persisted = True

    def schedule_phase_timer(room):
        if not room.phase_deadline:
            return
        token = f"{room.night}|{room.day}|{room.phase.value}|{room.phase_deadline}"
        if getattr(room, "_timer_token", None) == token:
            return
        room._timer_token = token
        deadline = datetime.fromisoformat(room.phase_deadline)

        def run():
            while True:
                remaining = (deadline - datetime.now(timezone.utc)).total_seconds()
                if remaining <= 0:
                    break
                socketio.sleep(min(1.0, remaining))
            if getattr(room, "_timer_token", None) != token:
                return
            if room.phase.value in {"LOBBY", "GAME_OVER"}:
                return
            try:
                if room.phase.value in NIGHT_ACTION_PHASE_VALUES:
                    result = engine.resolve_night(room)
                    socketio.emit("night_result", result, to=room.code)
                    persist_if_over(room)
                    emit_full_state(room)
                elif room.phase.value == "DISCUSSION":
                    engine.start_voting(room)
                    emit_full_state(room)
                elif room.phase.value == "VOTING":
                    result = engine.resolve_votes(room)
                    socketio.emit("vote_result", result, to=room.code)
                    persist_if_over(room)
                    emit_full_state(room)
            except ValueError:
                pass

        socketio.start_background_task(run)

    def start_afk_sweeper():
        def loop():
            while True:
                socketio.sleep(60)
                changed = []
                now = datetime.now(timezone.utc)
                for room in list(rooms.values()):
                    if room.phase.value in {"LOBBY", "GAME_OVER"}:
                        continue
                    try:
                        minutes = int(room.settings.get("afk_timeout_minutes", 10))
                    except (TypeError, ValueError):
                        minutes = 10
                    if minutes <= 0:
                        continue
                    for player in room.players.values():
                        if player.connected or player.is_bot or player.conductor or not player.disconnected_at:
                            continue
                        away = (now - datetime.fromisoformat(player.disconnected_at)).total_seconds()
                        if away >= minutes * 60:
                            player.is_bot = True
                            player.disconnected_at = None
                            room.log("admin", f"{player.name} was away too long; a bot now plays their seat", actor=player.id)
                            changed.append(room)
                for room in changed:
                    emit_full_state(room)

        socketio.start_background_task(loop)

    def route_chat(room, entry):
        if entry.get("anonymous"):
            # Ghost whispers reach everyone (living players show them as toasts).
            socketio.emit("chat_message", entry, to=room.code)
        else:
            for player in room.players.values():
                if player.sid and not player.alive:
                    socketio.emit("chat_message", entry, to=player.sid)

    start_afk_sweeper()

    @socketio.on("enter_game")
    def enter_game(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        player_id = data.get("player_id")
        if player_id and not engine.reconnect(room.code, player_id, request.sid, data.get("session_token", "")):
            emit("error_message", {"message": "Could not restore that player seat. Return to the lobby and rejoin the room."})
            return
        join_room(room.code)
        emit_full_state(room)

    @socketio.on("submit_action")
    def submit_action(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine.submit_action(room, data.get("player_id"), data.get("action"), data.get("target_id"))
            emit_full_state(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("resolve_night")
    def resolve_night(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine._require_host(room, data.get("player_id"))
            result = engine.resolve_night(room)
            socketio.emit("night_result", result, to=room.code)
            persist_if_over(room)
            emit_full_state(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("cast_vote")
    def cast_vote(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine.cast_vote(room, data.get("player_id"), data.get("target_id"))
            emit_full_state(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("resolve_votes")
    def resolve_votes(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine._require_host(room, data.get("player_id"))
            result = engine.resolve_votes(room)
            socketio.emit("vote_result", result, to=room.code)
            persist_if_over(room)
            emit_full_state(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("send_chat")
    def send_chat(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            entry = engine.send_chat(room, data.get("player_id"), data.get("text", ""), data.get("channel", "day"))
            route_chat(room, entry)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("send_whisper")
    def send_whisper(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            entry = engine.send_ghost_whisper(room, data.get("player_id"), data.get("text", ""))
            route_chat(room, entry)
            emit_full_state(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("request_debug")
    def request_debug(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            emit("debug_state", engine.debug_state(room, data.get("player_id")))
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("update_last_will")
    def update_last_will(data):
        room = rooms.get(data.get("code", "").upper())
        try:
            if not room:
                raise ValueError("Room not found.")
            require_player_session(room, data.get("player_id"), request.sid)
            engine.update_last_will(room, data.get("player_id"), data.get("text", ""))
            emit_full_state(room)
        except (ValueError, AttributeError) as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("update_notes")
    def update_notes(data):
        room = rooms.get(data.get("code", "").upper())
        try:
            if not room:
                raise ValueError("Room not found.")
            require_player_session(room, data.get("player_id"), request.sid)
            engine.update_notes(room, data.get("player_id"), data.get("text", ""))
            emit_full_state(room)
        except (ValueError, AttributeError) as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("update_suspicion")
    def update_suspicion(data):
        room = rooms.get(data.get("code", "").upper())
        try:
            if not room:
                raise ValueError("Room not found.")
            require_player_session(room, data.get("player_id"), request.sid)
            engine.update_suspicion(room, data.get("player_id"), data.get("target_id"), data.get("value", 50))
            emit_full_state(room)
        except (ValueError, AttributeError) as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("end_game")
    def end_game(data):
        room = rooms.get(data.get("code", "").upper())
        try:
            if not room:
                raise ValueError("Room not found.")
            require_player_session(room, data.get("player_id"), request.sid)
            engine.end_game(room, data.get("player_id"))
            persist_if_over(room)
            emit_full_state(room)
        except (ValueError, AttributeError) as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("play_again")
    def play_again(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            persist_if_over(room)
            engine.reset_to_lobby(room, data.get("player_id"))
            socketio.emit("game_reset", {"url": f"/room/{room.code}"}, to=room.code)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("leave_game")
    def leave_game(data):
        code = data.get("code", "").upper()
        room = rooms.get(code)
        player_id = data.get("player_id")
        if room:
            try:
                require_player_session(room, player_id, request.sid)
            except ValueError as exc:
                emit("error_message", {"message": str(exc)})
                return
        if room and player_id in room.players:
            player = room.players[player_id]
            player.connected = False
            player.sid = None
            player.disconnected_at = datetime.now(timezone.utc).isoformat()
            room.log("room", f"{player.name} left the game", actor=player_id)
        leave_room(code)
        emit("game_left", {"url": "/"})
