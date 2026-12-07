"""Interfaz común de los agentes."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from blackjack.observation import Observation
from blackjack.rules import Action


class Agent(ABC):
    @abstractmethod
    def act(self, observation: Observation, legal_actions: Sequence[Action]) -> Action:
        """Elige una de las acciones legales (apostar, comprar o jugar)."""

    def end_round(self, reward: float) -> None:
        """Recibe ``log_reward`` al terminar la mano."""
