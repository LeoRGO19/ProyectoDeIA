"""Agente First-Visit Monte Carlo Control.

Contiene:
- Tabla Q y conteo de visitas por par (estado, acción).
- Política epsilon-greedy (epsilon = 0 al evaluar).
- Actualización First-Visit al terminar cada mano con la recompensa de Kelly.
- Abstracción de estados para apuesta (tramos de saldo y conteo Hi-Lo), compra y juego
  (con soporte para Rayos X, Reemplazo y Escudo).
- Validación y entrenamiento compatibles con ``Blackjack-v1`` de Gymnasium.
- Guardado y carga de políticas en JSON.
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from agents.base import Agent
from blackjack.cards import sum_hand, usable_ace
from blackjack.observation import Observation
from blackjack.rules import Action, INITIAL_CHIPS, Phase, PowerUp
from blackjack.shoe import DECK

SHOE_CARDS = 52 * 6
BET_ORDER = (
    Action.BET_MIN,
    Action.BET_10,
    Action.BET_25,
    Action.BET_50,
    Action.BET_ALL_IN,
)


def true_count_bin(seen: Sequence[int], total_cards: int = SHOE_CARDS) -> int:
    """Conteo verdadero Hi-Lo discretizado en {-2, -1, 0, 1, 2}.

    Cartas bajas (2..6) suman +1; cartas altas (10 y As) restan -1.
    Si no hay cartas vistas (o zapato infinito reiniciado), devuelve 0.
    """
    total_seen = sum(seen)
    if total_seen <= 0:
        return 0
    low = sum(seen[1:6])  # valores 2..6 (índices 1..5)
    high = seen[0] + seen[9]  # As (índice 0) y 10/figuras (índice 9)
    running = low - high
    remaining_decks = max(0.5, (total_cards - total_seen) / 52.0)
    tc = running / remaining_decks
    if tc <= -2.0:
        return -2
    if tc <= -0.75:
        return -1
    if tc < 0.75:
        return 0
    if tc < 2.0:
        return 1
    return 2


def chips_tier(chips: int, initial: int = INITIAL_CHIPS) -> int:
    """Tramo de capital para estructurar la apuesta según el saldo:
    0: crítico (< 25 % del inicial)
    1: bajo (25 % .. 75 %)
    2: normal (75 % .. 150 %)
    3: alto (>= 150 %)
    """
    ratio = chips / initial
    if ratio < 0.25:
        return 0
    if ratio < 0.75:
        return 1
    if ratio < 1.5:
        return 2
    return 3


def card_group(card: int | None) -> int:
    """Agrupa una carta vista por Rayos X o última carta para compactar el estado:
    0: desconocida / no aplica
    1: as (1)
    2: baja (2..6)
    3: media (7..9)
    4: diez/figura (10)
    """
    if not card:
        return 0
    if card == 1:
        return 1
    if card <= 6:
        return 2
    if card <= 9:
        return 3
    return 4


class MCControlAgent(Agent):
    """Agente First-Visit Monte Carlo Control con política epsilon-greedy."""

    def __init__(
        self,
        *,
        epsilon: float = 0.1,
        epsilon_min: float = 0.01,
        epsilon_decay: float = 0.99995,
        alpha: float | None = None,
        gamma: float = 1.0,
        seed: int | None = None,
        training: bool = True,
        replacement: bool = False,
    ):
        self.epsilon = float(epsilon)
        self.epsilon_min = float(epsilon_min)
        self.epsilon_decay = float(epsilon_decay)
        self.alpha = alpha
        self.gamma = float(gamma)
        self.seed = seed
        self.rng = random.Random(seed)
        self.training = training
        self.replacement = replacement

        self.q_table: dict[tuple, dict[str, float]] = defaultdict(dict)
        self.visits: dict[tuple, dict[str, int]] = defaultdict(dict)
        self.episode: list[tuple[tuple, str]] = []
        self.episodes_trained: int = 0
        self.decision_times: list[float] = []

    def freeze(self) -> "MCControlAgent":
        """Congela la política (epsilon = 0, sin aprendizaje) para evaluación."""
        self.training = False
        self.epsilon = 0.0
        self.episode.clear()
        return self

    def encode_state(self, obs: Observation) -> tuple:
        """Transforma la observación en una clave discreta compacta."""
        tc = 0 if self.replacement else true_count_bin(obs.seen)
        tier = chips_tier(obs.chips)

        if obs.phase == Phase.BET:
            return ("bet", tier, tc)

        if obs.phase == Phase.BUY:
            bet_idx = BET_ORDER.index(obs.bet_level) if obs.bet_level in BET_ORDER else 0
            return ("buy", tier, tc, bet_idx)

        total = sum_hand(obs.hand)
        soft = int(usable_ace(obs.hand))
        up = obs.dealer_up or 0
        active_pu = obs.power_up.value if (obs.power_up and not obs.power_up_used) else "none"

        if obs.power_up == PowerUp.XRAY:
            # Con Rayos X se conoce la carta oculta del crupier y la próxima del zapato.
            dealer_two = sum_hand([up, obs.hole_card]) if obs.hole_card else up
            next_g = card_group(obs.next_card)
            return ("play_pu1", min(total, 22), soft, dealer_two, next_g)

        if active_pu == PowerUp.REPLACE.value:
            last_card = obs.hand[-1] if obs.hand else 0
            return ("play_pu2", min(total, 22), soft, up, card_group(last_card))

        if active_pu == PowerUp.SHIELD.value:
            return ("play_pu3", min(total, 22), soft, up)

        return ("play", min(total, 22), soft, up)

    def _best_action(self, state: tuple, legal_values: list[str]) -> str:
        q_state = self.q_table.get(state)
        if not q_state:
            # Heurística inicial neutra/conservadora cuando el estado nunca fue visitado:
            # en apuesta prefiere BET_MIN, en compra BUY_NONE, en juego estrategia básica.
            return self._default_action(state, legal_values)
        best_val = max(q_state.get(a, 0.0) for a in legal_values)
        best_candidates = [a for a in legal_values if q_state.get(a, 0.0) == best_val]
        if len(best_candidates) == 1:
            return best_candidates[0]
        default = self._default_action(state, legal_values)
        if default in best_candidates:
            return default
        return best_candidates[0]

    @staticmethod
    def _default_action(state: tuple, legal_values: list[str]) -> str:
        kind = state[0]
        if kind == "bet" and Action.BET_MIN.value in legal_values:
            return Action.BET_MIN.value
        if kind == "buy" and Action.BUY_NONE.value in legal_values:
            return Action.BUY_NONE.value
        if kind.startswith("play"):
            total, soft, up = state[1], state[2], state[3]
            if total > 21 and Action.USE_REPLACE.value in legal_values:
                return Action.USE_REPLACE.value
            if soft:
                stand = total >= 19 or (total == 18 and 2 <= up <= 8)
            else:
                stand = (
                    total >= 17
                    or (13 <= total <= 16 and 2 <= up <= 6)
                    or (total == 12 and 4 <= up <= 6)
                )
            preferred = Action.STAND.value if stand else Action.HIT.value
            if preferred in legal_values:
                return preferred
        return legal_values[0]

    def act(self, observation: Observation, legal_actions: Sequence[Action]) -> Action:
        state = self.encode_state(observation)
        legal_list = list(legal_actions)
        legal_values = [a.value for a in legal_list]

        if observation.phase == Phase.BET:
            if self.training and self.epsilon > 0.0 and self.rng.random() < self.epsilon:
                safe_bets = [
                    v for v in legal_values if v not in (Action.BET_ALL_IN.value, Action.BET_50.value)
                ] or legal_values
                chosen_val = self.rng.choice(safe_bets if self.rng.random() < 0.9 else legal_values)
            else:
                chosen_val = self._best_action(state, legal_values)
        else:
            if self.training and self.epsilon > 0.0 and self.rng.random() < self.epsilon:
                chosen_val = self.rng.choice(legal_values)
            else:
                chosen_val = self._best_action(state, legal_values)

        if self.training:
            self.episode.append((state, chosen_val))
        return Action(chosen_val)

    def act_gym_v1(self, gym_obs: tuple[int, int, int]) -> int:
        """Elige acción (0=STAND, 1=HIT) en ``Blackjack-v1`` de Gymnasium."""
        player_sum, dealer_up, usable = gym_obs
        state = ("play", min(int(player_sum), 22), int(bool(usable)), int(dealer_up))
        legal_values = [Action.STAND.value, Action.HIT.value]
        if self.training and self.epsilon > 0.0 and self.rng.random() < self.epsilon:
            chosen_val = self.rng.choice(legal_values)
        else:
            chosen_val = self._best_action(state, legal_values)
        if self.training:
            self.episode.append((state, chosen_val))
        return 1 if chosen_val == Action.HIT.value else 0

    def end_round(self, reward: float) -> None:
        """Actualización First-Visit Monte Carlo al terminar la mano."""
        if not self.training:
            self.episode.clear()
            return

        seen_pairs: set[tuple[tuple, str]] = set()
        steps = len(self.episode)
        for idx, (state, action_val) in enumerate(self.episode):
            pair = (state, action_val)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            g = (self.gamma ** (steps - 1 - idx)) * float(reward)
            n = self.visits[state].get(action_val, 0) + 1
            self.visits[state][action_val] = n
            old_q = self.q_table[state].get(action_val, 0.0)
            step_size = self.alpha if self.alpha is not None else (1.0 / n)
            self.q_table[state][action_val] = old_q + step_size * (g - old_q)

        self.episode.clear()
        self.episodes_trained += 1
        if self.epsilon > self.epsilon_min:
            self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)

    def train_on_gym_v1(self, episodes: int = 50_000, seed: int = 42) -> dict[str, float]:
        """Entrena y valida en ``Blackjack-v1`` de Gymnasium (fase 4.2)."""
        import gymnasium as gym

        env = gym.make("Blackjack-v1", natural=False, sab=False)
        for ep in range(episodes):
            obs, _ = env.reset(seed=seed + ep if ep == 0 else None)
            done = False
            reward = 0.0
            while not done:
                action = self.act_gym_v1(obs)
                obs, reward, terminated, truncated, _ = env.step(action)
                done = terminated or truncated
            self.end_round(float(reward))
        env.close()
        return {"episodes": episodes, "states": len(self.q_table)}

    def basic_strategy_agreement(self) -> float:
        """Fracción de estados base (totales 12..20, crupier 1..10, duro/suave)
        en los que la política greedy coincide con la estrategia básica S17.
        """
        matches = 0
        total_checked = 0
        for soft in (0, 1):
            low = 13 if soft else 12
            for total in range(low, 21):
                for up in range(1, 11):
                    state = ("play", total, soft, up)
                    greedy = self._best_action(state, [Action.STAND.value, Action.HIT.value])
                    if soft:
                        stand = total >= 19 or (total == 18 and 2 <= up <= 8)
                    else:
                        stand = (
                            total >= 17
                            or (13 <= total <= 16 and 2 <= up <= 6)
                            or (total == 12 and 4 <= up <= 6)
                        )
                    basic_action = Action.STAND.value if stand else Action.HIT.value
                    matches += int(greedy == basic_action)
                    total_checked += 1
        return matches / total_checked if total_checked else 0.0

    def save(self, path: str | Path) -> None:
        """Guarda la tabla Q, visitas y metadatos en formato JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        entries = []
        for state, actions in self.q_table.items():
            entries.append(
                {
                    "state": list(state),
                    "q": actions,
                    "visits": self.visits.get(state, {}),
                }
            )
        payload = {
            "episodes_trained": self.episodes_trained,
            "epsilon": self.epsilon,
            "epsilon_min": self.epsilon_min,
            "epsilon_decay": self.epsilon_decay,
            "alpha": self.alpha,
            "gamma": self.gamma,
            "replacement": self.replacement,
            "entries": entries,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    @classmethod
    def load(cls, path: str | Path, *, freeze: bool = True) -> "MCControlAgent":
        """Carga una política guardada desde JSON."""
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        agent = cls(
            epsilon=0.0 if freeze else payload.get("epsilon", 0.0),
            epsilon_min=payload.get("epsilon_min", 0.01),
            epsilon_decay=payload.get("epsilon_decay", 0.99995),
            alpha=payload.get("alpha"),
            gamma=payload.get("gamma", 1.0),
            training=not freeze,
            replacement=payload.get("replacement", False),
        )
        agent.episodes_trained = int(payload.get("episodes_trained", 0))
        for item in payload.get("entries", []):
            state = tuple(item["state"])
            agent.q_table[state] = {k: float(v) for k, v in item["q"].items()}
            agent.visits[state] = {k: int(v) for k, v in item.get("visits", {}).items()}
        if freeze:
            agent.freeze()
        return agent
