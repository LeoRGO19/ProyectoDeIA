"""Motor por decisiones. Los agentes solo reciben Observation y acciones legales."""

from dataclasses import dataclass, field
from time import perf_counter

from blackjack.cards import is_bust, is_natural, outcome, sum_hand
from blackjack.events import Event
from blackjack.observation import Observation
from blackjack.powerups import PURCHASES, can_buy, loss, replace_last, xray
from blackjack.rules import (
    Action, COOLDOWN_HANDS, INITIAL_CHIPS, MIN_BET, Phase, PowerUp,
    bet_amount, log_reward, price,
)
from blackjack.shoe import Shoe

BETS = (Action.BET_MIN, Action.BET_10, Action.BET_25, Action.BET_50, Action.BET_ALL_IN)


@dataclass
class Hand:
    cards: list = field(default_factory=list)
    level: Action | None = None
    power: PowerUp | None = None
    used: bool = False
    paid: int = 0
    replaced: bool = False

    def available(self, power):
        return self.power == power and not self.used

    @property
    def natural(self):
        return not self.replaced and is_natural(self.cards)


@dataclass(frozen=True)
class Result:
    round: int
    seat: int
    before: int
    bet: int
    purchase: PowerUp | None
    used: bool
    price: int
    outcome: int
    delta: int
    after: int
    ruined: bool
    reload: int
    balance: int
    reward: float


class Table:
    def __init__(self, players=1, *, seed=None, shoe=None, powers=tuple(PowerUp),
                 mode="survival", horizon=None):
        if players not in (1, 2) or mode not in ("survival", "fixed"):
            raise ValueError("Cantidad de jugadores o modo inválido")
        if mode == "fixed" and (not isinstance(horizon, int) or horizon < 1):
            raise ValueError("El horizonte fijo requiere una cantidad positiva de rondas")
        self.players = players
        self.seed = seed
        self.shoe = Shoe(seed) if shoe is None else shoe
        self.powers = frozenset(PowerUp(p) for p in powers)
        self.mode = mode
        self.horizon = horizon
        self.chips = [INITIAL_CHIPS] * players
        self.cooldown = [0] * players
        self.seen = [0] * 10
        self.round = 0
        self.phase = None
        self.finished = False
        self.winner = None
        self.history = []
        self.events = []

    @property
    def seat(self):
        return self.order[self.turn] if self.phase is not None else None

    def emit(self, kind, seat=None, **data):
        self.events.append(Event(kind, seat, data))

    def start_round(self):
        if self.finished or self.phase is not None:
            raise RuntimeError("La mesa no puede empezar otra ronda")
        first = self.round % self.players
        self.order = [(first + i) % self.players for i in range(self.players)]
        self.round += 1
        self.turn = 0
        self.phase = Phase.BET
        self.hands = [Hand() for _ in self.order]
        self.dealer = []
        self.events = []
        self.emit("round_start", round=self.round, seed=self.seed, chips=self.chips.copy())
        if self.shoe.needs_shuffle():
            self.shoe.shuffle()
            self.seen = [0] * 10
            self.emit("shuffle")

    def observation(self):
        seat = self.seat
        if seat is None:
            raise RuntimeError("No hay decisión pendiente")
        hand = self.hands[seat]
        rival = self.hands[1-seat] if self.players == 2 else None
        hole = upcoming = None
        if hand.power == PowerUp.XRAY and self.phase == Phase.PLAY:
            hole, upcoming = xray(self.shoe, self.dealer)
        return Observation(
            phase=self.phase, chips=self.chips[seat], seen=tuple(self.seen),
            cooldown=self.cooldown[seat], bet_level=hand.level,
            rival_bet_level=rival.level if rival else None, hand=tuple(hand.cards),
            dealer_up=self.dealer[0] if self.dealer else None,
            rival_hand=tuple(rival.cards) if rival else (), power_up=hand.power,
            power_up_used=hand.used, hole_card=hole, next_card=upcoming,
        )

    def legal_actions(self):
        if self.phase is None:
            return ()
        hand = self.hands[self.seat]
        if self.phase == Phase.BET:
            return BETS
        if self.phase == Phase.BUY:
            buys = [a for a, p in PURCHASES.items() if p in self.powers
                    and self.cooldown[self.seat] == 0 and can_buy(p, self.chips[self.seat], hand.level)]
            return (Action.BUY_NONE, *buys)
        actions = [Action.STAND]
        if sum_hand(hand.cards) < 21:
            actions.append(Action.HIT)
        if hand.available(PowerUp.REPLACE):
            actions.append(Action.USE_REPLACE)
        if hand.available(PowerUp.SHIELD):
            actions.append(Action.USE_SHIELD)
        return tuple(actions)

    def step(self, action, *, seconds=0.0):
        action = Action(action)
        if action not in self.legal_actions():
            raise ValueError(f"Acción ilegal: {action}")
        seat = self.seat
        hand = self.hands[seat]
        if self.phase == Phase.BET:
            hand.level = action
            self.emit("bet", seat, level=action.value)
        elif self.phase == Phase.BUY:
            if action in PURCHASES:
                hand.power = PURCHASES[action]
                hand.paid = price(hand.power, self.chips[seat])
                self.emit("buy", seat, power_up=hand.power.value, price=hand.paid)
        else:
            self.emit("action", seat, action=action.value, seconds=seconds)
            if action == Action.STAND:
                self.turn += 1
            elif action == Action.HIT:
                self._draw(seat)
            elif action == Action.USE_REPLACE:
                old, new = replace_last(hand.cards, self.shoe)
                self.seen[new - 1] += 1
                hand.used = hand.replaced = True
                self.emit("replace", seat, old=old, new=new)
            else:
                hand.used = True
            self._advance_play()
            return

        self.turn += 1
        if self.turn == self.players:
            self.turn = 0
            if self.phase == Phase.BET:
                self.phase = Phase.BUY
            else:
                self._deal()

    def _draw(self, seat=None, hidden=False):
        card = self.shoe.draw()
        cards = self.dealer if seat is None else self.hands[seat].cards
        cards.append(card)
        if not hidden:
            self.seen[card - 1] += 1
        self.emit("card", seat, card=card, hidden=hidden)

    def _deal(self):
        for i in range(2):
            for seat in self.order:
                self._draw(seat)
            self._draw(hidden=i == 1)
        self.phase = Phase.PLAY
        for hand in self.hands:
            if hand.power == PowerUp.XRAY:
                hand.used = True
        if is_natural(self.dealer):
            self._settle()
        else:
            self._advance_play()

    def _advance_play(self):
        while self.turn < self.players:
            hand = self.hands[self.seat]
            if sum_hand(hand.cards) < 21 or hand.available(PowerUp.REPLACE):
                return
            if sum_hand(hand.cards) == 21 and hand.available(PowerUp.SHIELD):
                return
            self.turn += 1
        self._settle()

    def _settle(self):
        hole = self.dealer[1]
        self.emit("reveal", card=hole)
        self.seen[hole - 1] += 1
        if any(not h.natural and not is_bust(h.cards) for h in self.hands):
            while sum_hand(self.dealer) < 17:
                self._draw()

        results = []
        for seat, hand in enumerate(self.hands):
            before = self.chips[seat]
            stake = bet_amount(hand.level, before, hand.paid)
            result = outcome(hand.cards, self.dealer, hand.natural)
            winnings = -loss(stake, hand.power == PowerUp.SHIELD and hand.used) if result < 0 else result * stake
            delta = winnings - hand.paid
            after = before + delta
            ruined = after < MIN_BET
            reload = INITIAL_CHIPS - after if ruined and self.mode == "fixed" else 0
            balance = after + reload
            results.append(Result(self.round, seat, before, stake, hand.power, hand.used,
                                  hand.paid, result, delta, after, ruined, reload, balance,
                                  log_reward(before, after)))
            self.chips[seat] = balance
            self.cooldown[seat] = (COOLDOWN_HANDS if hand.power else max(0, self.cooldown[seat] - 1))
            self.emit("payout", seat, bet=stake, delta=delta, chips=after, reload=reload)
        self.history.append(tuple(results))
        self.phase = None
        if self.mode == "fixed":
            self.finished = self.round >= self.horizon
        elif any(r.ruined for r in results):
            self.finished = True
            solvent = [r.seat for r in results if not r.ruined]
            self.winner = solvent[0] if solvent else None

    def play_round(self, agents):
        if len(agents) != self.players:
            raise ValueError("Se requiere un agente por asiento")
        self.start_round()
        while self.phase is not None:
            obs, legal = self.observation(), self.legal_actions()
            start = perf_counter()
            action = agents[self.seat].act(obs, legal)
            self.step(action, seconds=perf_counter() - start)
        results = self.history[-1]
        for agent, result in zip(agents, results):
            agent.end_round(result.reward)
        return results
