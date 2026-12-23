def require_player_session(room, player_id: str | None, sid: str):
    """Bind client supplied player IDs to the socket that owns the seat."""
    player = room.players.get(player_id) if player_id else None
    if not player or player.sid != sid or not player.connected:
        raise ValueError("Your player session is not active. Reconnect from the device that joined this room.")
    return player
