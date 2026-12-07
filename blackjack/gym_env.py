"""Gymnasium de un asiento. Las acciones válidas se indican en info."""

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from blackjack.rules import Action, Phase, PowerUp
from blackjack.shoe import InfiniteShoe, Shoe
from blackjack.table import Table

ACTIONS = tuple(Action)
PHASES = (None, *Phase)
POWERS = (None, *PowerUp)


class BlackjackEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, *, replacement=False, powers=tuple(PowerUp), mode="survival", horizon=None):
        self.shoe_type = InfiniteShoe if replacement else Shoe
        self.options = dict(powers=tuple(powers), mode=mode, horizon=horizon)
        self.action_space = spaces.Discrete(len(ACTIONS))
        self.observation_space = spaces.Dict({
            "phase": spaces.Discrete(len(PHASES)),
            "chips": spaces.Box(0, np.inf, shape=(1,), dtype=np.float64),
            "seen": spaces.Box(0, np.iinfo(np.int64).max, shape=(10,), dtype=np.int64),
            "cooldown": spaces.Discrete(6),
            "bet_level": spaces.Discrete(6),
            "hand": spaces.Sequence(spaces.Discrete(10, start=1)),
            "dealer_up": spaces.Discrete(11),
            "power_up": spaces.Discrete(len(POWERS)),
            "power_up_used": spaces.Discrete(2),
            "hole_card": spaces.Discrete(11),
            "next_card": spaces.Discrete(11),
        })
        self.table = None

    def _state(self):
        table = self.table
        obs = table.observation() if table.phase else None
        return {
            "phase": PHASES.index(table.phase),
            "chips": np.array(table.chips, dtype=np.float64),
            "seen": np.array(table.seen, dtype=np.int64),
            "cooldown": table.cooldown[0],
            "bet_level": ACTIONS.index(obs.bet_level) + 1 if obs and obs.bet_level else 0,
            "hand": obs.hand if obs else (),
            "dealer_up": (obs.dealer_up or 0) if obs else 0,
            "power_up": POWERS.index(obs.power_up if obs else None),
            "power_up_used": int(obs.power_up_used) if obs else 0,
            "hole_card": (obs.hole_card or 0) if obs else 0,
            "next_card": (obs.next_card or 0) if obs else 0,
        }

    def _info(self):
        legal = self.table.legal_actions()
        return {"action_mask": np.array([a in legal for a in ACTIONS], dtype=np.int8)}

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        shoe_seed = int(self.np_random.integers(2**63 - 1))
        self.table = Table(seed=shoe_seed, shoe=self.shoe_type(shoe_seed), **self.options)
        self.table.start_round()
        return self._state(), self._info()

    def step(self, action):
        if self.table is None or self.table.finished:
            raise gym.error.ResetNeeded("Inicia un episodio con reset()")
        if not self.action_space.contains(action):
            raise ValueError("Índice de acción inválido")
        self.table.step(ACTIONS[action])
        result = None
        if self.table.phase is None:
            result = self.table.history[-1][0]
            if not self.table.finished:
                self.table.start_round()
        info = self._info()
        if result:
            info["result"] = result
        ended = self.table.finished
        return (self._state(), result.reward if result else 0.0,
                ended and self.table.mode == "survival", ended and self.table.mode == "fixed", info)
