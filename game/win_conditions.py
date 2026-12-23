from game.roles import FACTION_MAFIA, FACTION_TOWN, FACTION_VAMPIRE


def evaluate_win(room, last_death_cause: str | None = None) -> dict | None:
    living = room.living
    if not living:
        return {"faction": "Nobody", "winners": [], "reason": "No living players remain."}

    if last_death_cause == "vote":
        for death in room.deaths_this_cycle:
            player = room.players[death["player_id"]]
            if death["cause"] == "vote" and player.role == "jester":
                player.stats["jester_wins"] += 1
                return {"faction": "Jester", "winners": [player.id], "reason": "The Jester was voted out."}

    original = next((p for p in room.players.values() if p.role == "original_vampire"), None)
    if original and original.alive and all(p.faction == FACTION_VAMPIRE for p in living):
        return {"faction": FACTION_VAMPIRE, "winners": [p.id for p in living if p.faction == FACTION_VAMPIRE], "reason": "All living players are Vampires and the Original Vampire lives."}

    mafia = [p for p in living if p.faction == FACTION_MAFIA]
    vampires = [p for p in living if p.faction == FACTION_VAMPIRE]
    town = [p for p in living if p.faction == FACTION_TOWN]
    non_mafia = [p for p in living if p.faction != FACTION_MAFIA]

    # Spec-recommended condition: Mafia wins at voting parity with non-Mafia
    # players (1 Mafia at small tables makes this safe; the old 2-Mafia small
    # deck was the reason a stricter rule was briefly considered).
    if mafia and len(mafia) >= len(non_mafia) and not vampires:
        return {"faction": FACTION_MAFIA, "winners": [p.id for p in mafia], "reason": "Mafia reached voting parity/control."}
    if not mafia and not vampires and town:
        return {"faction": FACTION_TOWN, "winners": [p.id for p in town], "reason": "Town eliminated Mafia and Vampire threats."}

    # Deadlock breaker: a single survivor whose faction cannot trigger the
    # conditions above (e.g. a converted Vampire after the Original died, or a
    # lone Jester) would otherwise stall the game forever.
    if len(living) == 1:
        last = living[0]
        return {"faction": last.faction or "Nobody", "winners": [last.id], "reason": f"{last.name} is the last one standing."}
    return None
