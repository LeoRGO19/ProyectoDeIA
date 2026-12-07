"""Agente aleatorio, para probar la mesa y la interfaz sin los agentes reales."""

import random

from agents.base import Agent


class RandomAgent(Agent):
    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def act(self, observation, legal_actions):
        return self.rng.choice(list(legal_actions))
