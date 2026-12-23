from .state import PHASE_ORDER, Phase


def next_phase(current: Phase) -> Phase:
    if current == Phase.LOBBY:
        return Phase.ROLE_ASSIGNMENT
    if current == Phase.ROLE_ASSIGNMENT:
        return Phase.NIGHT_START
    try:
        index = PHASE_ORDER.index(current)
    except ValueError:
        return Phase.NIGHT_START
    return PHASE_ORDER[(index + 1) % len(PHASE_ORDER)]
