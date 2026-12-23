from dataclasses import dataclass


@dataclass
class Action:
    actor_id: str
    target_id: str
    kind: str
