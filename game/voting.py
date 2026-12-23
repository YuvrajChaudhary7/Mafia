from collections import Counter


def resolve_vote(room) -> dict:
    counts = Counter(room.votes.values())
    for target_id, count in counts.items():
        if target_id in room.players:
            room.players[target_id].stats["votes_received"] += count
    if not counts:
        room.log("vote_resolution", "No votes cast")
        return {"eliminated": None, "tie": False, "counts": {}}
    highest = max(counts.values())
    leaders = [pid for pid, count in counts.items() if count == highest]
    if len(leaders) > 1:
        room.log("vote_resolution", "Vote tied; nobody died")
        return {"eliminated": None, "tie": True, "counts": dict(counts)}
    eliminated_id = leaders[0]
    player = room.players[eliminated_id]
    player.alive = False
    player.stats["deaths"] += 1
    room.deaths_this_cycle.append({"player_id": eliminated_id, "cause": "vote", "role": player.role})
    room.log("death", f"{player.name} was voted out", target=eliminated_id)
    return {"eliminated": eliminated_id, "tie": False, "counts": dict(counts)}


def public_vote_payload(room, result: dict) -> dict:
    names = {pid: player.name for pid, player in room.players.items()}
    totals = {names.get(pid, pid): count for pid, count in result["counts"].items()}
    payload = {"totals": totals, "tie": result["tie"], "eliminated": names.get(result["eliminated"])}
    if not room.settings.get("secret_voting"):
        payload["votes"] = {names.get(voter, voter): names.get(target, target) for voter, target in room.votes.items()}
    return payload
