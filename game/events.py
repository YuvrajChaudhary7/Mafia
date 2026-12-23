import random


EVENT_LABELS = {
    "blackout": "Blackout",
    "poison": "Poison Night",
    "fog": "Fog Night",
    "safe": "Safe Night",
    "blood_trail": "Blood Trail",
    "ghost_whisper": "Ghost Whisper",
    "masked": "Masked Night",
    "antidote": "Antidote Night",
    "mirror": "Mirror Night",
    "silent_day": "Silent Night",
    "marked": "Marked Player",
    "chaos": "Chaos Night",
}


EVENT_DESCRIPTIONS = {
    "blackout": "The lights are out — the Detective and Tracker get no reliable information tonight.",
    "poison": "A random player is poisoned and will die after the next night unless protected or cured.",
    "fog": "Heavy fog blinds the Tracker tonight; the Detective still works.",
    "safe": "One random player is secretly immune to the Mafia kill tonight — even the Mafia don't know who.",
    "blood_trail": "If anyone is attacked tonight, the Tracker senses that the victim was visited.",
    "ghost_whisper": "Each dead player may send one anonymous whisper to the living.",
    "masked": "The Tracker sees only that 'someone' visited — faces are hidden tonight.",
    "antidote": "One poisoned player is quietly cured tonight.",
    "mirror": "Very rare: Detective results are reversed tonight — friend reads as foe.",
    "silent_day": "The town is hushed tomorrow; let the silence do the talking.",
    "marked": "One random player is secretly marked (informational only).",
    "chaos": "Chaos! Two minor events strike on the same night.",
}


def event_details(active_events) -> list[dict[str, str]]:
    return [
        {
            "key": key,
            "name": EVENT_LABELS.get(key, key),
            "description": EVENT_DESCRIPTIONS.get(key, ""),
        }
        for key in sorted(active_events)
    ]


INCOMPATIBLE = [
    {"blackout", "fog"},
    {"blackout", "masked"},
    {"blackout", "blood_trail"},
]

# Documented per spec: Mirror Night reverses Detective results, so it must be
# very rare. Weights below 1.0 make an event proportionally less likely.
EVENT_WEIGHTS = {
    "mirror": 0.2,
}


def _weighted_pick(candidates: list[str], rng=random) -> str:
    weights = [EVENT_WEIGHTS.get(key, 1.0) for key in candidates]
    roll = rng.random() * sum(weights)
    upto = 0.0
    for key, weight in zip(candidates, weights):
        upto += weight
        if roll <= upto:
            return key
    return candidates[-1]


def choose_events(room, rng=random) -> set[str]:
    if not room.settings.get("random_events"):
        return set()
    enabled = [k for k, v in room.settings.get("enabled_events", {}).items() if v]
    if not enabled:
        return set()
    # Random events should flavor play, not dominate every night.
    if rng.random() > 0.35:
        return set()
    first = _weighted_pick(enabled, rng)
    if first != "chaos":
        return {first}
    candidates = [e for e in enabled if e != "chaos"]
    rng.shuffle(candidates)
    chosen: set[str] = set()
    for candidate in candidates:
        if len(chosen) == 2:
            break
        trial = chosen | {candidate}
        if not any(rule <= trial for rule in INCOMPATIBLE):
            chosen.add(candidate)
    return chosen or {"marked"}


def apply_event_start(room, rng=random) -> list[str]:
    notices = []
    living = room.living
    if not living:
        return notices
    if "poison" in room.active_events:
        target = rng.choice(living)
        target.poisoned_at_night = room.night
        target.journal.append(f"Night {room.night}: You were poisoned. You may die after the next night unless cured.")
        target.feed.append({"icon": "storm", "text": "You were poisoned. You may die after the next night unless cured.", "night": room.night, "day": room.day, "phase": room.phase.value, "kind": "personal"})
        room.log("random_event", f"{target.name} was poisoned", target=target.id)
        notices.append("A poisoned fate has begun.")
    if "safe" in room.active_events:
        target = rng.choice(living)
        room.actions.setdefault("event", {})["safe_target"] = target.id
        room.log("random_event", f"{target.name} is secretly safe from Mafia tonight", target=target.id)
        notices.append("Someone is shielded from the Mafia tonight.")
    if "antidote" in room.active_events:
        poisoned = [p for p in living if p.poisoned_at_night is not None]
        if poisoned:
            target = rng.choice(poisoned)
            target.poisoned_at_night = None
            target.journal.append(f"Night {room.night}: An antidote cured your poison.")
            room.log("random_event", f"{target.name} was cured by antidote", target=target.id)
    if "marked" in room.active_events:
        target = rng.choice(living)
        target.marked = True
        target.journal.append(f"Night {room.night}: You were marked. Assumption: marked is informational only in this version.")
        room.log("random_event", f"{target.name} was marked", target=target.id)
    if "ghost_whisper" in room.active_events and room.dead:
        listener = rng.choice(living)
        ghost = rng.choice(room.dead)
        faction = ghost.faction or "Town"
        listener.journal.append(f"Night {room.night}: A ghost whispers — the departed {ghost.name} belonged to the {faction}.")
        room.log("random_event", f"A ghost whispered to {listener.name}", target=listener.id)
        notices.append("A restless spirit shared a secret.")
    return notices
