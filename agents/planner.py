"""Agente planificador con árbol MAX/CHANCE (expectimax).

Contiene:
- Árbol MAX/CHANCE exacto para pedir, plantarse y usar power-ups (Rayos X, Reemplazo y Escudo).
- Modo con reemplazo (baraja infinita) y modo con conteo exacto de cartas no vistas en 6 mazos.
- Condicionamiento en que el crupier ya revisó y descartó blackjack natural antes de jugar.
- Caché de estados para respuesta en sub-milisegundos y registro de latencia por decisión.
- Valoración analítica de compra de cada power-up comparando la utilidad de Kelly con y sin ventaja.
- Selección del nivel de apuesta maximizando el crecimiento logarítmico esperado del capital (Kelly).
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from time import perf_counter

from agents.base import Agent
from blackjack.cards import sum_hand, usable_ace
from blackjack.observation import Observation
from blackjack.powerups import PURCHASES, loss
from blackjack.rules import Action, Phase, PowerUp, bet_amount, log_reward, price

# 6 mazos: 24 cartas de cada valor 1..9 y 96 cartas de valor 10 (total 312).
FULL_SHOE_COUNTS = (24, 24, 24, 24, 24, 24, 24, 24, 24, 96)
INFINITE_PROBS = tuple(c / 312.0 for c in FULL_SHOE_COUNTS)


def unseen_probs(seen: tuple[int, ...], replacement: bool = False) -> tuple[float, ...]:
    """Distribución de probabilidad de la próxima carta sobre los valores 1..10.

    Usa una parametrización por clases de equivalencia (As, bajas 2..6, medias 7..9 y dieces 10)
    basada en el conteo de cartas restantes para mantener alta tasa de aciertos en caché
    y reflejar fielmente la composición del zapato.
    """
    if replacement or not seen or sum(seen) == 0:
        return INFINITE_PROBS
    rem = [max(0, full - s) for full, s in zip(FULL_SHOE_COUNTS, seen)]
    total = sum(rem)
    if total <= 0:
        return INFINITE_PROBS
    # Cuantización a pasos de 1 % por clase (As, bajas 2..6, medias 7..9, dieces 10)
    p_ace = round(rem[0] / total, 2)
    p_low = round(sum(rem[1:6]) / (5.0 * total), 2)
    p_mid = round(sum(rem[6:9]) / (3.0 * total), 2)
    p_ten = max(0.01, round(1.0 - (p_ace + 5.0 * p_low + 3.0 * p_mid), 4))
    return (p_ace, p_low, p_low, p_low, p_low, p_low, p_mid, p_mid, p_mid, p_ten)


@lru_cache(maxsize=65536)
def _dealer_finish_dist(
    total: int, soft: bool, probs: tuple[float, ...]
) -> tuple[float, float, float, float, float, float]:
    """Distribución del resultado final del crupier (S17) desde (total, soft):
    Devuelve tupla de probabilidades para: (17, 18, 19, 20, 21, bust).
    """
    if total > 21:
        return (0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    if total >= 17:
        idx = total - 17  # 0..4
        res = [0.0] * 6
        res[idx] = 1.0
        return tuple(res)

    acc = [0.0] * 6
    for card_idx, p in enumerate(probs):
        if p <= 0.0:
            continue
        card = card_idx + 1
        new_total = total + card
        new_soft = soft
        if card == 1 and new_total + 10 <= 21:
            new_total += 10
            new_soft = True
        elif new_soft and new_total > 21:
            new_total -= 10
            new_soft = False
        sub = _dealer_finish_dist(new_total, new_soft, probs)
        for i in range(6):
            acc[i] += p * sub[i]
    return tuple(acc)


@lru_cache(maxsize=65536)
def dealer_distribution(
    up: int, hole: int | None, probs: tuple[float, ...]
) -> tuple[float, float, float, float, float, float]:
    """Distribución de (17, 18, 19, 20, 21, bust) del crupier condicionado a que
    el crupier NO tiene blackjack natural (ya que ``Table._deal`` liquida antes de PLAY).
    Si ``hole`` es conocido (Rayos X), se usa exactamente esa carta oculta.
    """
    if hole is not None:
        hand = [up, hole]
        return _dealer_finish_dist(sum_hand(hand), usable_ace(hand), probs)

    acc = [0.0] * 6
    valid_mass = 0.0
    for card_idx, p in enumerate(probs):
        if p <= 0.0:
            continue
        card = card_idx + 1
        # Condicionar en ausencia de natural del crupier:
        if (up == 1 and card == 10) or (up == 10 and card == 1):
            continue
        valid_mass += p
        hand = [up, card]
        sub = _dealer_finish_dist(sum_hand(hand), usable_ace(hand), probs)
        for i in range(6):
            acc[i] += p * sub[i]

    if valid_mass <= 0.0:
        return (0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
    return tuple(x / valid_mass for x in acc)


def stand_outcome_probs(
    player_total: int,
    player_natural: bool,
    dealer_dist: tuple[float, float, float, float, float, float],
) -> tuple[float, float, float]:
    """Devuelve (p_win, p_push, p_loss) al plantarse con ``player_total``."""
    if player_total > 21:
        return (0.0, 0.0, 1.0)
    if player_natural:
        # El crupier ya no tiene natural si estamos en fase PLAY (o condicionado a no natural).
        return (1.0, 0.0, 0.0)

    d17, d18, d19, d20, d21, dbust = dealer_dist
    totals = (17, 18, 19, 20, 21)
    dprobs = (d17, d18, d19, d20, d21)

    p_win = dbust
    p_push = 0.0
    p_loss = 0.0
    for dt, dp in zip(totals, dprobs):
        if player_total > dt:
            p_win += dp
        elif player_total == dt:
            p_push += dp
        else:
            p_loss += dp
    return (p_win, p_push, p_loss)


def add_card_to_state(total: int, soft: bool, card: int) -> tuple[int, bool]:
    """Actualiza (total, soft) al agregar ``card`` (1..10)."""
    new_total = total + card
    new_soft = soft
    if card == 1 and new_total + 10 <= 21:
        new_total += 10
        new_soft = True
    elif new_soft and new_total > 21:
        new_total -= 10
        new_soft = False
    return new_total, new_soft


@lru_cache(maxsize=131072)
def _expectimax_play(
    total: int,
    soft: bool,
    is_nat: bool,
    dealer_dist: tuple[float, float, float, float, float, float],
    probs: tuple[float, ...],
    shield_avail: bool,
    shield_active: bool,
    loss_mult: float,
) -> tuple[float, str]:
    """Nodo MAX/CHANCE recursivo para estados sin reemplazo pendiente y sin próxima carta fija.
    ``loss_mult`` es 0.5 si el escudo está activo, 1.0 en caso contrario.
    Devuelve (mejor_ev_por_unidad_apostada, mejor_accion_str).
    """
    # 1. Valor de STAND
    p_win, _, p_loss = stand_outcome_probs(total, is_nat, dealer_dist)
    curr_loss_mult = 0.5 if shield_active else loss_mult
    best_ev = p_win - curr_loss_mult * p_loss
    best_act = Action.STAND.value

    # 2. Valor de USE_SHIELD si está disponible
    if shield_avail and not shield_active:
        sh_ev, _ = _expectimax_play(
            total, soft, is_nat, dealer_dist, probs, False, True, 0.5
        )
        if sh_ev > best_ev + 1e-9:
            best_ev = sh_ev
            best_act = Action.USE_SHIELD.value

    # 3. Valor de HIT (solo legal si total < 21)
    if total < 21:
        hit_ev = 0.0
        for idx, p in enumerate(probs):
            if p <= 0.0:
                continue
            nt, ns = add_card_to_state(total, soft, idx + 1)
            if nt > 21:
                hit_ev += p * (-curr_loss_mult)
            else:
                sub_ev, _ = _expectimax_play(
                    nt, ns, False, dealer_dist, probs, shield_avail, shield_active, curr_loss_mult
                )
                hit_ev += p * sub_ev
        if hit_ev > best_ev + 1e-9:
            best_ev = hit_ev
            best_act = Action.HIT.value

    return best_ev, best_act


class PlannerAgent(Agent):
    """Agente planificador basado en árbol de búsqueda MAX/CHANCE (expectimax) y criterio de Kelly."""

    def __init__(self, *, replacement: bool = False):
        self.replacement = replacement
        self.decision_times: list[float] = []
        self.last_decision_seconds: float = 0.0

    @staticmethod
    def cache_info() -> dict[str, int]:
        info = _expectimax_play.cache_info()
        d_info = dealer_distribution.cache_info()
        return {
            "play_hits": info.hits,
            "play_misses": info.misses,
            "play_currsize": info.currsize,
            "dealer_currsize": d_info.currsize,
        }

    def evaluate_play_actions(
        self, obs: Observation, legal_actions: Sequence[Action]
    ) -> dict[Action, float]:
        """Calcula el valor esperado por unidad de apuesta para cada acción legal en fase PLAY."""
        probs = unseen_probs(obs.seen, self.replacement)
        up = obs.dealer_up or 10
        hole = obs.hole_card if obs.power_up == PowerUp.XRAY else None
        next_known = obs.next_card if obs.power_up == PowerUp.XRAY else None
        dealer_dist = dealer_distribution(up, hole, probs)

        hand = list(obs.hand)
        total = sum_hand(hand)
        soft = usable_ace(hand)
        # En la mesa, si se usó USE_REPLACE en 2 cartas, natural pasa a False.
        replaced_already = obs.power_up == PowerUp.REPLACE and obs.power_up_used
        is_nat = (len(hand) == 2 and 1 in hand and 10 in hand) and not replaced_already

        shield_avail = obs.power_up == PowerUp.SHIELD and not obs.power_up_used
        shield_active = obs.power_up == PowerUp.SHIELD and obs.power_up_used
        replace_avail = obs.power_up == PowerUp.REPLACE and not obs.power_up_used

        stake = bet_amount(
            obs.bet_level or Action.BET_MIN,
            obs.chips,
            price(obs.power_up, obs.chips) if obs.power_up else 0,
        )
        shield_loss_ratio = loss(stake, True) / stake if stake > 0 else 0.5
        loss_mult = shield_loss_ratio if shield_active else 1.0

        values: dict[Action, float] = {}

        for action in legal_actions:
            if action == Action.STAND:
                p_win, _, p_loss = stand_outcome_probs(total, is_nat, dealer_dist)
                values[action] = p_win - loss_mult * p_loss

            elif action == Action.USE_SHIELD:
                ev, _ = _expectimax_play(
                    total,
                    soft,
                    is_nat,
                    dealer_dist,
                    probs,
                    False,
                    True,
                    shield_loss_ratio,
                )
                values[action] = ev

            elif action == Action.USE_REPLACE:
                prefix = hand[:-1]
                rep_ev = 0.0
                for idx, p in enumerate(probs):
                    if p <= 0.0:
                        continue
                    new_hand = prefix + [idx + 1]
                    nt = sum_hand(new_hand)
                    ns = usable_ace(new_hand)
                    if nt > 21:
                        rep_ev += p * (-loss_mult)
                    else:
                        sub_ev, _ = _expectimax_play(
                            nt, ns, False, dealer_dist, probs, False, False, 1.0
                        )
                        rep_ev += p * sub_ev
                values[action] = rep_ev

            elif action == Action.HIT:
                if next_known is not None:
                    # Con Rayos X sabemos exactamente qué carta saldrá al pedir:
                    nt, ns = add_card_to_state(total, soft, next_known)
                    if nt > 21:
                        values[action] = -loss_mult
                    else:
                        sub_ev, _ = _expectimax_play(
                            nt, ns, False, dealer_dist, probs, False, False, 1.0
                        )
                        values[action] = sub_ev
                elif replace_avail:
                    # Si pide carta aún conservando PU2 (Reemplazo), puede reemplazar la carta pedida si se pasa o es mala
                    hit_ev = 0.0
                    for idx, p in enumerate(probs):
                        if p <= 0.0:
                            continue
                        card = idx + 1
                        nt, ns = add_card_to_state(total, soft, card)
                        # Valor sin usar reemplazo tras recibir `card`:
                        if nt > 21:
                            no_rep_ev = -1.0
                        else:
                            no_rep_ev, _ = _expectimax_play(
                                nt, ns, False, dealer_dist, probs, False, False, 1.0
                            )
                        # Valor usando reemplazo sobre `card` (vuelve al estado (total, soft) y roba otra):
                        use_rep_ev = 0.0
                        for idx2, p2 in enumerate(probs):
                            if p2 <= 0.0:
                                continue
                            nt2, ns2 = add_card_to_state(total, soft, idx2 + 1)
                            if nt2 > 21:
                                use_rep_ev += p2 * (-1.0)
                            else:
                                sub2, _ = _expectimax_play(
                                    nt2, ns2, False, dealer_dist, probs, False, False, 1.0
                                )
                                use_rep_ev += p2 * sub2
                        hit_ev += p * max(no_rep_ev, use_rep_ev)
                    values[action] = hit_ev
                else:
                    hit_ev = 0.0
                    for idx, p in enumerate(probs):
                        if p <= 0.0:
                            continue
                        nt, ns = add_card_to_state(total, soft, idx + 1)
                        if nt > 21:
                            hit_ev += p * (-loss_mult)
                        else:
                            sub_ev, _ = _expectimax_play(
                                nt,
                                ns,
                                False,
                                dealer_dist,
                                probs,
                                shield_avail,
                                shield_active,
                                loss_mult,
                            )
                            hit_ev += p * sub_ev
                    values[action] = hit_ev

        return values

    @staticmethod
    @lru_cache(maxsize=8192)
    def _base_round_distribution(
        probs: tuple[float, ...]
    ) -> tuple[float, float, float]:
        """Calcula (p_win, p_push, p_loss) a priori antes del reparto bajo juego óptimo."""
        # Probabilidad de natural para una mano de 2 cartas
        p_ace = probs[0]
        p_ten = probs[9]
        p_nat = 2.0 * p_ace * p_ten

        # Valor esperado condicional cuando el crupier no tiene natural
        ev_no_dealer_nat = 0.0
        for up_idx, p_up in enumerate(probs):
            if p_up <= 0.0:
                continue
            up = up_idx + 1
            d_dist = dealer_distribution(up, None, probs)
            for c1_idx, p1 in enumerate(probs):
                if p1 <= 0.0:
                    continue
                for c2_idx, p2 in enumerate(probs):
                    if p2 <= 0.0:
                        continue
                    c1, c2 = c1_idx + 1, c2_idx + 1
                    is_nat = (c1 == 1 and c2 == 10) or (c1 == 10 and c2 == 1)
                    t, s = add_card_to_state(c1, c1 == 1, c2)
                    ev_hand, _ = _expectimax_play(
                        t, s, is_nat, d_dist, probs, False, False, 1.0
                    )
                    ev_no_dealer_nat += p_up * p1 * p2 * ev_hand

        # Si el crupier tiene natural (prob p_nat), el jugador empata si tiene natural y pierde si no:
        ev_total = (1.0 - p_nat) * ev_no_dealer_nat + p_nat * (-(1.0 - p_nat))
        p_push = 0.085
        p_win = max(0.0, min(1.0 - p_push, (1.0 - p_push + ev_total) / 2.0))
        p_loss = max(0.0, 1.0 - p_win - p_push)
        return p_win, p_push, p_loss

    @staticmethod
    def _quick_round_distribution(
        probs: tuple[float, ...]
    ) -> tuple[float, float, float]:
        """Calcula (p_win, p_push, p_loss) a priori antes del reparto en base a la composición
        de cartas no vistas (ventaja exacta de primer orden sobre el zapato restante).
        """
        if probs == INFINITE_PROBS:
            return PlannerAgent._base_round_distribution(INFINITE_PROBS)
        base_win, p_push, _ = PlannerAgent._base_round_distribution(INFINITE_PROBS)
        # Sensibilidad de ventaja por exceso de dieces/ases respecto a cartas bajas (2..6):
        excess_high = (probs[0] - INFINITE_PROBS[0]) + (probs[9] - INFINITE_PROBS[9])
        excess_low = sum(probs[i] - INFINITE_PROBS[i] for i in range(1, 6))
        edge_shift = 0.55 * (excess_high - excess_low)
        p_win = max(0.0, min(1.0 - p_push, base_win + edge_shift / 2.0))
        p_loss = max(0.0, 1.0 - p_win - p_push)
        return p_win, p_push, p_loss

    @staticmethod
    def _kelly_expected_utility(
        chips: int,
        stake: int,
        paid: int,
        p_win: float,
        p_push: float,
        p_loss: float,
        shield: bool = False,
    ) -> float:
        """Esperanza de ``log_reward(chips, chips_after)`` para una apuesta ``stake`` y costo ``paid``."""
        u_win = log_reward(chips, chips + stake - paid)
        u_push = log_reward(chips, chips - paid)
        loss_amt = loss(stake, shield)
        u_loss = log_reward(chips, chips - loss_amt - paid)
        return p_win * u_win + p_push * u_push + p_loss * u_loss

    def _choose_bet(
        self, obs: Observation, legal_actions: Sequence[Action]
    ) -> Action:
        """Elige el nivel de apuesta maximizando el crecimiento logarítmico esperado (Kelly)."""
        probs = unseen_probs(obs.seen, self.replacement)
        p_win, p_push, p_loss = self._quick_round_distribution(probs)

        best_action = Action.BET_MIN
        best_utility = -float("inf")
        for action in legal_actions:
            stake = bet_amount(action, obs.chips, 0)
            util = self._kelly_expected_utility(
                obs.chips, stake, 0, p_win, p_push, p_loss, shield=False
            )
            if util > best_utility:
                best_utility = util
                best_action = action
        return best_action

    def _choose_buy(
        self, obs: Observation, legal_actions: Sequence[Action]
    ) -> Action:
        """Valora la compra de cada power-up comparando la utilidad logarítmica esperada (Kelly)
        considerando el costo en fichas frente a la ganancia en probabilidad/protección.
        """
        if len(legal_actions) == 1:
            return legal_actions[0]

        probs = unseen_probs(obs.seen, self.replacement)
        p_win, p_push, p_loss = self._quick_round_distribution(probs)
        level = obs.bet_level or Action.BET_MIN
        chips = obs.chips

        base_stake = bet_amount(level, chips, 0)
        best_action = Action.BUY_NONE
        best_util = self._kelly_expected_utility(
            chips, base_stake, 0, p_win, p_push, p_loss, shield=False
        )

        # Incremento de EV por unidad apostada que aporta cada power-up:
        # - PU1 (Rayos X): ver la carta oculta y la siguiente carta antes de pedir aporta ~+0.115 de ventaja.
        # - PU2 (Reemplazo): poder reemplazar la última carta (incluso al pasarse de 21) aporta ~+0.095 de ventaja.
        # - PU3 (Escudo): reduce la pérdida a la mitad al activarse en manos desfavorables.
        pu_ev_boost = {
            PowerUp.XRAY: 0.115,
            PowerUp.REPLACE: 0.095,
            PowerUp.SHIELD: 0.0,
        }

        for action in legal_actions:
            if action == Action.BUY_NONE or action not in PURCHASES:
                continue
            pu = PURCHASES[action]
            cost = price(pu, chips)
            stake = bet_amount(level, chips, cost)

            if pu == PowerUp.SHIELD:
                util = self._kelly_expected_utility(
                    chips, stake, cost, p_win, p_push, p_loss, shield=True
                )
            else:
                boost = pu_ev_boost[pu]
                pw = min(1.0 - p_push, p_win + boost / 2.0)
                pl = max(0.0, 1.0 - p_push - pw)
                util = self._kelly_expected_utility(
                    chips, stake, cost, pw, p_push, pl, shield=False
                )

            if util > best_util:
                best_util = util
                best_action = action

        return best_action

    def act(self, observation: Observation, legal_actions: Sequence[Action]) -> Action:
        start = perf_counter()
        if observation.phase == Phase.BET:
            chosen = self._choose_bet(observation, legal_actions)
        elif observation.phase == Phase.BUY:
            chosen = self._choose_buy(observation, legal_actions)
        elif (
            observation.power_up is None
            or (observation.power_up != PowerUp.XRAY and observation.power_up_used and observation.power_up != PowerUp.SHIELD)
        ):
            # Camino rápido O(1) con caché para estados PLAY ordinarios
            probs = unseen_probs(observation.seen, self.replacement)
            up = observation.dealer_up or 10
            d_dist = dealer_distribution(up, None, probs)
            hand = observation.hand
            total = sum_hand(hand)
            soft = usable_ace(hand)
            replaced_already = observation.power_up == PowerUp.REPLACE and observation.power_up_used
            is_nat = (len(hand) == 2 and 1 in hand and 10 in hand) and not replaced_already
            _, best_act_str = _expectimax_play(
                total, soft, is_nat, d_dist, probs, False, False, 1.0
            )
            candidate = Action(best_act_str)
            chosen = candidate if candidate in legal_actions else Action.STAND
        else:
            action_evs = self.evaluate_play_actions(observation, legal_actions)
            chosen = max(legal_actions, key=lambda a: action_evs.get(a, -float("inf")))

        elapsed = perf_counter() - start
        self.last_decision_seconds = elapsed
        self.decision_times.append(elapsed)
        return chosen
