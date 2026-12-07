"""Registro de lo que pasa en una ronda, para la interfaz y la evaluación.

Un evento por línea en formato JSON. ``seat`` es 0 o 1, o None para el crupier y la mesa.

Tipos y datos:
    round_start  round, seed, chips
    bet          level
    buy          power_up, price        (oculto para el rival)
    card         card, hidden
    action       action, seconds
    replace      old, new
    reveal       card
    payout       bet, delta, chips
    shuffle      -
"""

import json
from dataclasses import asdict, dataclass, field

KINDS = frozenset(
    "round_start bet buy card action replace reveal payout shuffle".split()
)


@dataclass(frozen=True)
class Event:
    kind: str
    seat: int | None = None
    data: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"Tipo de evento desconocido: {self.kind}")

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, line: str) -> "Event":
        return cls(**json.loads(line))


def load_log(path) -> list[Event]:
    with open(path, encoding="utf-8") as file:
        return [Event.from_json(line) for line in file if line.strip()]
