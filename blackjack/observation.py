"""Información visible para un agente. Nunca expone el orden del zapato.

Cartas: 1 = as, 2-9, 10 = diez y figuras.
"""

from dataclasses import dataclass

from blackjack.rules import Action, Phase, PowerUp


@dataclass(frozen=True)
class Observation:
    phase: Phase
    chips: int  # fichas antes de apostar en esta mano
    seen: tuple[int, ...]  # cartas visibles desde el último barajado, por valor (as..10)
    cooldown: int  # manos que faltan para poder comprar

    # Apuesta
    bet_level: Action | None = None
    rival_bet_level: Action | None = None  # visible si el rival ya apostó

    # Mano (vacía antes del reparto)
    hand: tuple[int, ...] = ()
    dealer_up: int | None = None
    rival_hand: tuple[int, ...] = ()

    # Power-up propio (el del rival es oculto)
    power_up: PowerUp | None = None
    power_up_used: bool = False

    # Solo con Rayos X
    hole_card: int | None = None
    next_card: int | None = None
