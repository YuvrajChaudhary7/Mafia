from dataclasses import dataclass


FACTION_MAFIA = "Mafia"
FACTION_TOWN = "Town"
FACTION_VAMPIRE = "Vampire"
FACTION_INDEPENDENT = "Independent"


@dataclass(frozen=True)
class Role:
    key: str
    name: str
    faction: str
    description: str
    ability: str
    action: str | None = None


ROLES = {
    "godfather": Role(
        "godfather",
        "Godfather",
        FACTION_MAFIA,
        "Mafia leader. Appears innocent to the Detective.",
        "False Identity: Detective sees you as Not Mafia. You share one Mafia kill.",
        "mafia_kill",
    ),
    "mafia": Role("mafia", "Mafia", FACTION_MAFIA, "Mafia partner.", "Choose one shared Mafia kill.", "mafia_kill"),
    "doctor": Role("doctor", "Doctor", FACTION_TOWN, "Protects players at night.", "Protect one player. One self-save per game; no same target twice in a row.", "protect"),
    "detective": Role("detective", "Detective", FACTION_TOWN, "Investigates alignment clues.", "Investigate one player every night.", "investigate"),
    "tracker": Role("tracker", "Tracker", FACTION_TOWN, "Tracks movement.", "Learn who a player visited, without learning why.", "track"),
    "silencer": Role("silencer", "Silencer", FACTION_TOWN, "Blocks daytime speech.", "Silence one player for the next day; no same target twice in a row.", "silence"),
    "citizen": Role("citizen", "Citizen", FACTION_TOWN, "Town member with vote power.", "Use discussion, voting, notes, suspicion, and last will."),
    "original_vampire": Role("original_vampire", "Original Vampire", FACTION_VAMPIRE, "Founder of the Vampire faction.", "Coordinate one shared conversion per night.", "convert"),
    "vampire": Role("vampire", "Vampire", FACTION_VAMPIRE, "Converted Vampire faction member.", "Coordinate one shared conversion per night.", "convert"),
    "jester": Role("jester", "Jester", FACTION_INDEPENDENT, "Wants to be voted out.", "Win immediately if eliminated by day vote."),
}


BASE_ROLE_DECK = [
    "godfather",
    "mafia",
    "doctor",
    "doctor",
    "detective",
    "tracker",
    "silencer",
    "original_vampire",
    "jester",
]

# Small-table deck: the 5-player minimum, expanding tier-by-tier until the
# full master-spec deck takes over at 9 players.
SMALL_ROLE_DECK = ["mafia", "doctor", "detective", "tracker"]
TIERED_ADDITIONS = {6: "silencer", 7: "original_vampire", 8: "doctor"}


def build_role_deck(player_count: int) -> list[str]:
    if player_count < 5:
        raise ValueError("At least 5 players are required to play.")
    if player_count >= 9:
        deck = BASE_ROLE_DECK[:player_count]
    else:
        deck = list(SMALL_ROLE_DECK)
        for seats in range(6, player_count + 1):
            deck.append(TIERED_ADDITIONS[seats])
    while len(deck) < player_count:
        deck.append("citizen")
    return deck


def faction_for(role_key: str) -> str:
    return ROLES[role_key].faction


def detective_result(role_key: str, mirror: bool = False, blackout: bool = False) -> str:
    if blackout:
        return "No reliable result"
    if role_key in {"godfather", "citizen", "doctor", "detective", "tracker", "silencer", "jester"}:
        result = "Not Mafia"
    elif role_key == "mafia":
        result = "Mafia"
    elif role_key in {"original_vampire", "vampire"}:
        result = "Vampire"
    else:
        result = "Not Mafia"
    if mirror and result in {"Mafia", "Not Mafia"}:
        return "Not Mafia" if result == "Mafia" else "Mafia"
    return result
