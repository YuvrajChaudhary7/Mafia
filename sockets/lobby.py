from flask import request
from flask_socketio import emit, join_room, leave_room

from game.engine import MafiaEngine, rooms
from sockets.auth import require_player_session


engine = MafiaEngine(rooms)


def register_lobby_sockets(socketio):
    def broadcast_lobby(room):
        socketio.emit("room_state", engine.public_state(room), to=room.code)

    @socketio.on("create_room")
    def create_room(data):
        try:
            room, player, token = engine.create_room(data.get("name", ""), request.sid, include_token=True)
            join_room(room.code)
            emit("room_created", {"code": room.code, "player_id": player.id, "session_token": token, "url": f"/room/{room.code}"})
            broadcast_lobby(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("join_room")
    def join_existing(data):
        try:
            room, player, token = engine.join_room(data.get("code", ""), data.get("name", ""), request.sid, include_token=True)
            join_room(room.code)
            emit("joined_room", {"code": room.code, "player_id": player.id, "session_token": token, "url": f"/room/{room.code}"})
            broadcast_lobby(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("watch_room")
    def watch_room(data):
        code = data.get("code", "").upper()
        room = rooms.get(code)
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        player_id = data.get("player_id")
        if player_id:
            if player_id not in room.players or not engine.reconnect(room.code, player_id, request.sid, data.get("session_token", "")):
                emit("error_message", {"message": "Could not restore that player seat. Rejoin the room to get a new seat."})
                return
        join_room(room.code)
        broadcast_lobby(room)

    @socketio.on("update_settings")
    def update_settings(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine.update_settings(room, data.get("player_id"), data.get("settings", {}))
            broadcast_lobby(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("start_game")
    def start_game(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine.start_game(room, data.get("player_id"))
            broadcast_lobby(room)
            socketio.emit("game_started", {"url": f"/game/{room.code}"}, to=room.code)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("toggle_ready")
    def toggle_ready(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine.set_ready(room, data.get("player_id"), bool(data.get("ready", True)))
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})
            return
        if room.phase.value == "LOBBY" and engine.all_humans_ready(room):
            host_id = next((p.id for p in room.players.values() if p.host), None)
            try:
                engine.start_game(room, host_id)
                broadcast_lobby(room)
                socketio.emit("game_started", {"url": f"/game/{room.code}"}, to=room.code)
                return
            except ValueError:
                # Not enough players yet: stay in the lobby and keep waiting.
                pass
        broadcast_lobby(room)

    @socketio.on("leave_room")
    def leave_room_event(data):
        code = data.get("code", "").upper()
        room = rooms.get(code)
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})
            return
        room = engine.leave_room(code, data.get("player_id"))
        leave_room(code)
        if room:
            broadcast_lobby(room)

    @socketio.on("kick_player")
    def kick_player(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            target = room.players.get(data.get("target_id"))
            engine.kick_player(room, data.get("player_id"), data.get("target_id"))
            if target and target.sid:
                socketio.emit("player_kicked", {"url": "/"}, to=target.sid)
                leave_room(room.code, sid=target.sid)
            broadcast_lobby(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("fill_bots")
    def fill_bots(data):
        room = rooms.get(data.get("code", "").upper())
        if not room:
            emit("error_message", {"message": "Room not found."})
            return
        try:
            require_player_session(room, data.get("player_id"), request.sid)
            engine.fill_with_bots(room, data.get("player_id"))
            broadcast_lobby(room)
        except ValueError as exc:
            emit("error_message", {"message": str(exc)})

    @socketio.on("disconnect")
    def disconnect():
        room = engine.disconnect_sid(request.sid)
        if room:
            broadcast_lobby(room)
