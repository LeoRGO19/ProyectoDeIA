"""Constantes y cálculos de las reglas acordadas en la fase 0 (ver PLAN.md)."""

import math
from enum import Enum

INITIAL_CHIPS = 1000
MIN_BET = 10
COOLDOWN_HANDS = 5  # manos que hay que jugar antes de volver a comprar


class Phase(str, Enum):
    """Fases en las que un agente decide."""

    BET = "bet"
    BUY = "buy"
    PLAY = "play"


class PowerUp(str, Enum):
    XRAY = "pu1"
    REPLACE = "pu2"
    SHIELD = "pu3"


class Action(str, Enum):
    BET_MIN = "bet_min"
    BET_10 = "bet_10"
    BET_25 = "bet_25"
    BET_50 = "bet_50"
    BET_ALL_IN = "bet_all_in"
    BUY_NONE = "buy_none"
    BUY_XRAY = "buy_pu1"
    BUY_REPLACE = "buy_pu2"
    BUY_SHIELD = "buy_pu3"
    HIT = "hit"
    STAND = "stand"
    USE_REPLACE = "use_pu2"
    USE_SHIELD = "use_pu3"


PRICE_PERCENT = {PowerUp.XRAY: 8, PowerUp.SHIELD: 7, PowerUp.REPLACE: 5}
BET_PERCENT = {Action.BET_10: 10, Action.BET_25: 25, Action.BET_50: 50}


def _percent(chips: int, percent: int) -> int:
    """Porcentaje entero, redondeando 0,5 hacia arriba."""
    return (chips * percent + 50) // 100


def price(power_up: PowerUp, chips: int) -> int:
    """Precio sobre las fichas que el agente tiene antes de apostar."""
    return max(1, _percent(chips, PRICE_PERCENT[power_up]))


def bet_amount(level: Action, chips: int, paid: int = 0) -> int:
    """Fichas apostadas. El power-up (``paid``) se paga primero."""
    available = chips - paid
    if available < MIN_BET:
        raise ValueError("No alcanzan las fichas para la apuesta mínima")
    if level is Action.BET_ALL_IN:
        return available
    if level is Action.BET_MIN:
        return MIN_BET
    return min(available, max(MIN_BET, _percent(chips, BET_PERCENT[level])))


def log_reward(chips_before: int, chips_after: int) -> float:
    """Recompensa de Kelly. El piso de 1 ficha evita log(0) al perder un all-in."""
    return math.log(max(chips_after, 1) / chips_before)
