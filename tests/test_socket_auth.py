import unittest

from app import app, socketio
from game.engine import rooms


class SocketSessionTests(unittest.TestCase):
    def test_kicked_player_is_not_left_in_room_broadcasts(self):
        host = socketio.test_client(app)
        guest = socketio.test_client(app)
        code = None
        try:
            host.emit("create_room", {"name": "Kick Host"})
            created = next(event["args"][0] for event in host.get_received() if event["name"] == "room_created")
            code = created["code"]
            guest.emit("join_room", {"code": code, "name": "Kick Guest"})
            joined = next(event["args"][0] for event in guest.get_received() if event["name"] == "joined_room")
            guest.get_received()

            host.emit("kick_player", {
                "code": code,
                "player_id": created["player_id"],
                "target_id": joined["player_id"],
            })
            self.assertTrue(any(event["name"] == "player_kicked" for event in guest.get_received()))
            self.assertNotIn(joined["player_id"], rooms[code].players)

            host.emit("fill_bots", {"code": code, "player_id": created["player_id"]})
            self.assertFalse(any(event["name"] == "room_state" for event in guest.get_received()))
        finally:
            host.disconnect()
            guest.disconnect()
            if code:
                rooms.pop(code, None)

    def test_authenticated_socket_can_start_and_advance_a_match(self):
        host = socketio.test_client(app)
        code = None
        try:
            host.emit("create_room", {"name": "Flow Host"})
            created = next(event["args"][0] for event in host.get_received() if event["name"] == "room_created")
            code = created["code"]
            player_id = created["player_id"]
            token = created["session_token"]
            room = rooms[code]

            host.emit("update_settings", {
                "code": code,
                "player_id": player_id,
                "settings": {"timers_enabled": False, "random_events": False},
            })
            host.emit("fill_bots", {"code": code, "player_id": player_id})
            host.emit("start_game", {"code": code, "player_id": player_id})
            self.assertEqual(room.phase.value, "MAFIA_PHASE")
            self.assertEqual(len(room.living), 5)

            host.emit("enter_game", {"code": code, "player_id": player_id, "session_token": token})
            self.assertTrue(any(event["name"] == "private_state" for event in host.get_received()))
            host.emit("resolve_night", {"code": code, "player_id": player_id})
            self.assertEqual(room.phase.value, "DISCUSSION")
        finally:
            host.disconnect()
            if code:
                rooms.pop(code, None)

    def test_player_id_cannot_be_used_from_another_socket(self):
        host = socketio.test_client(app)
        attacker = socketio.test_client(app)
        code = None
        try:
            host.emit("create_room", {"name": "Session Host"})
            created = next(event["args"][0] for event in host.get_received() if event["name"] == "room_created")
            code = created["code"]
            room = rooms[code]

            attacker.emit("fill_bots", {"code": code, "player_id": created["player_id"]})
            events = attacker.get_received()
            self.assertTrue(any(event["name"] == "error_message" for event in events))
            self.assertEqual(len(room.players), 1)

            host.emit("fill_bots", {"code": code, "player_id": created["player_id"]})
            host.get_received()
            self.assertEqual(len(room.players), 5)
        finally:
            host.disconnect()
            attacker.disconnect()
            if code:
                rooms.pop(code, None)

    def test_private_reconnect_token_restores_the_seat(self):
        original = socketio.test_client(app)
        attacker = socketio.test_client(app)
        restored = None
        code = None
        try:
            original.emit("create_room", {"name": "Reconnect Host"})
            created = next(event["args"][0] for event in original.get_received() if event["name"] == "room_created")
            code = created["code"]
            player = rooms[code].players[created["player_id"]]
            token = created["session_token"]

            original.disconnect()
            self.assertFalse(player.connected)

            attacker.emit("watch_room", {
                "code": code,
                "player_id": player.id,
                "session_token": "incorrect-token",
            })
            events = attacker.get_received()
            self.assertTrue(any(event["name"] == "error_message" for event in events))
            self.assertFalse(any(event["name"] == "room_state" for event in events))
            self.assertFalse(player.connected)

            restored = socketio.test_client(app)
            restored.emit("watch_room", {
                "code": code,
                "player_id": player.id,
                "session_token": token,
            })
            self.assertTrue(any(event["name"] == "room_state" for event in restored.get_received()))
            self.assertTrue(player.connected)
            self.assertIsNotNone(player.sid)
        finally:
            if restored and restored.is_connected():
                restored.disconnect()
            attacker.disconnect()
            if code:
                rooms.pop(code, None)


if __name__ == "__main__":
    unittest.main()
