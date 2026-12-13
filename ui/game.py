"""Mesa de juego. Dibuja lo que cuenta el registro de eventos de Table.

La mesa (blackjack.table.Table) avanza solo cuando no hay animaciones pendientes. Cada paso de la mesa
genera eventos; aquí se convierten en una cola de pasos con duración (repartir, girar, pagar...).
"""
from __future__ import annotations

import math
import random
from collections import deque
from pathlib import Path

import pygame

from agents.mc_control import MCControlAgent
from agents.planner import PlannerAgent
from blackjack.cards import is_bust, is_natural, sum_hand
from blackjack.powerups import PURCHASES, can_buy
from blackjack.rules import INITIAL_CHIPS, MIN_BET, Action, Phase, PowerUp, bet_amount, price
from blackjack.table import Table
from ui.app import DEALERS, Scene
from ui.resources import GOLD, H, W
from ui.widgets import ChipChoice, DrinkChoice, ImageButton, TextChoice

MODEL = Path(__file__).resolve().parent.parent / "experiments" / "artifacts" / "models" / "all" / "mc_all_final.json"

CARD_SCALE = 0.55
CARD_W, CARD_H = round(200 * CARD_SCALE), round(280 * CARD_SCALE)
SHOE_ORIGIN = (1053, 190)
DEALER_CENTER = (640, 190)
HAND_Y = 472
DRINK = {PowerUp.XRAY: "vodka", PowerUp.REPLACE: "whisky", PowerUp.SHIELD: "beer"}
POWER_NAME = {PowerUp.XRAY: "X-Ray", PowerUp.REPLACE: "Swap", PowerUp.SHIELD: "Shield"}
CHIP_VALUES = (1000, 500, 100, 50, 10, 1)

AGENT_INFO = {
    "monte_carlo": ("MONTE CARLO", "agents/monte_carlo.png"),
    "planner": ("PLANNER", "agents/planner.png"),
    "you": ("YOU", "agents/you.png"),
}


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class CardSprite:
    def __init__(self, scene: "GameScene", value: int, face_up: bool, pos) -> None:
        self.scene = scene
        self.set_identity(value)
        self.face_up = face_up
        self.x, self.y = pos
        self.start = self.target = (self.x, self.y)
        self.mt, self.md = 1.0, 1.0           # progreso y duración del movimiento
        self.size = 0.9                         # escala relativa (crece al salir del zapato)
        self.size_from = self.size_to = self.size
        self.flip_t: float | None = None
        self.flip_d = 0.5
        self.flip_pending: tuple | None = None
        self.alpha = 255

    def set_identity(self, value: int) -> None:
        rng = self.scene.rng
        self.value = value
        self.rank = "A" if value == 1 else str(value) if value < 10 else rng.choice("JQK")
        self.suit = rng.choice("CDHS")

    def move_to(self, pos, dur: float, size: float = 1.0) -> None:
        self.start, self.target = (self.x, self.y), pos
        self.mt, self.md = 0.0, max(dur, 0.01)
        self.size_from, self.size_to = self.size, size

    def flip(self, face_up: bool, dur: float = 0.5, identity: int | None = None) -> None:
        self.flip_pending = (face_up, identity)
        self.flip_t, self.flip_d = 0.0, dur

    @property
    def busy(self) -> bool:
        return self.mt < 1.0 or self.flip_t is not None

    def update(self, dt: float) -> None:
        if self.mt < 1.0:
            self.mt = min(1.0, self.mt + dt / self.md)
            e = ease(self.mt)
            self.x = self.start[0] + (self.target[0] - self.start[0]) * e
            self.y = self.start[1] + (self.target[1] - self.start[1]) * e
            self.size = self.size_from + (self.size_to - self.size_from) * e
        if self.flip_t is not None:
            before = self.flip_t
            self.flip_t = min(1.0, self.flip_t + dt / self.flip_d)
            if before < 0.5 <= self.flip_t:
                self.face_up, ident = self.flip_pending
                if ident is not None:
                    self.set_identity(ident)
            if self.flip_t >= 1.0:
                self.flip_t = None

    def draw(self, surf: pygame.Surface, peek: bool = False) -> None:
        res = self.scene.res
        deck = self.scene.deck
        path = f"{deck}/{self.suit}/card_{self.rank}{self.suit}.png" if self.face_up else f"{deck}/card_back.png"
        img = res.image(path, CARD_SCALE)
        k = self.size
        w, h = img.get_width() * k, img.get_height() * k
        if self.flip_t is not None:
            w *= max(0.04, abs(math.cos(math.pi * self.flip_t)))
            h *= 1 + 0.08 * math.sin(math.pi * self.flip_t)
        img = pygame.transform.smoothscale(img, (max(2, int(w)), max(2, int(h)))) if (w, h) != img.get_size() else img
        rect = img.get_rect(center=(self.x, self.y))
        shadow = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 70), shadow.get_rect(), border_radius=8)
        surf.blit(shadow, rect.move(3, 4))
        if self.alpha < 255:
            img = img.copy()
            img.set_alpha(self.alpha)
        surf.blit(img, rect)
        if peek and not self.face_up and self.flip_t is None:
            front = res.image(f"{deck}/{self.suit}/card_{self.rank}{self.suit}.png", CARD_SCALE).copy()
            front.set_alpha(150)
            surf.blit(front, rect)


class Seat:
    def __init__(self, index: int, cx: int, kind: str) -> None:
        self.index, self.cx, self.kind = index, cx, kind
        self.cards: list[CardSprite] = []
        self.bet = 0
        self.power: PowerUp | None = None
        self.power_state = ""          # "", "empty", "active"
        self.chips = INITIAL_CHIPS
        self.banner: tuple[str, str, float] | None = None   # (nombre, texto, tiempo)
        self.pop = 0.0
        self.balance_flash = 0.0

    @property
    def half(self) -> int:
        return 250 if self.cx == 640 else 200


class GameScene(Scene):
    SPEEDS = (0.5, 1.0, 2.0, 4.0, 8.0)

    def __init__(self, app) -> None:
        super().__init__(app)
        st = app.settings
        self.deck, self.dealer_key = st.deck, st.dealer
        if st.seed is None:
            st.seed = random.randrange(1_000_000)
        self.seed = st.seed
        self.rng = random.Random(self.seed ^ 0x5EED)
        self.mode = st.mode
        self.limit = st.rounds
        kinds = {"you": ["you"], "monte_carlo": ["monte_carlo"], "planner": ["planner"],
                 "both": ["monte_carlo", "planner"]}[self.mode]
        self.kinds = kinds
        self.human = kinds == ["you"]
        self.agents = [None if k == "you" else self.make_agent(k) for k in kinds]
        self.table = Table(players=len(kinds), seed=self.seed, mode="survival")
        xs = [640] if len(kinds) == 1 else [346, 806]
        self.seats = [Seat(i, xs[i], k) for i, k in enumerate(kinds)]
        self.stats = [self.new_stats() for _ in kinds]
        self.table_img = res_bg = self.res.background(f"table/table_{len(kinds)}p.png")
        self.dealer_cards: list[CardSprite] = []
        self.leaving: list[CardSprite] = []      # cartas que salen de la mesa (swap)
        self.queue: deque = deque()
        self.current = None
        self.wait = 0.0
        self.speed_i = 1
        self.paused = False
        self.think = 0.0
        self.round_over = True
        self.round_no = 0
        self.shoe_left = 312
        self.shoe_shake = 0.0
        self.floaters: list[dict] = []
        self.fx: list[dict] = []
        self.hint = ""
        self.next_card: int | None = None
        self.hole_peek = False
        self.after_round = 0.0
        self.pre_buy: Action | None = None      # compra elegida antes de apostar (solo humano)
        self.pre_done = False
        self.menu_title = ""
        self.menu_rect: pygame.Rect | None = None
        self.ending = False
        self.buttons: list[ImageButton] = []
        self.button_key = None
        self.menu_btn = ImageButton(self.res, "spectator", "spec_menu", center=(1200, 632), tag="menu", scale=0.6)
        self.spec = []
        if not self.human:        # controles de simulación pequeños, en la esquina inferior derecha
            tags = (("spec_slower", "slower"), ("spec_pause", "pause"), ("spec_faster", "faster"), ("spec_restart", "restart"))
            self.spec = [ImageButton(self.res, "spectator", name, center=(x, 632), tag=tag, scale=0.6)
                         for (name, tag), x in zip(tags, (1016, 1062, 1108, 1154))]

    @staticmethod
    def new_stats() -> dict:
        return {"played": 0, "won": 0, "lost": 0, "push": 0, "bj": 0, "bust": 0, "think": [],
                "bets": {a: 0 for a in ("bet_min", "bet_10", "bet_25", "bet_50", "bet_all_in")},
                "bought": 0, "pu": {"xray": 0, "swap": 0, "shield": 0}, "used": 0, "spent": 0}

    def record(self, s: int, result, name: str) -> None:
        """Acumula las estadísticas de una mano terminada."""
        st, hand = self.stats[s], self.table.hands[s]
        st["played"] += 1
        st["won" if result.outcome > 0 else "lost" if result.outcome < 0 else "push"] += 1
        st["bj"] += name == "blackjack"
        st["bust"] += name == "bust"
        st["bets"][hand.level.value] += 1
        if hand.power is not None:
            st["bought"] += 1
            st["pu"][{PowerUp.XRAY: "xray", PowerUp.REPLACE: "swap", PowerUp.SHIELD: "shield"}[hand.power]] += 1
            st["spent"] += hand.paid
            st["used"] += bool(hand.used)

    # ------------------------------------------------------------------ agentes
    @staticmethod
    def make_agent(kind: str):
        if kind == "monte_carlo":
            return MCControlAgent.load(MODEL, freeze=True)
        return PlannerAgent(replacement=False)

    # ------------------------------------------------------------------ cola de pasos
    def push(self, duration: float, fn=None) -> None:
        self.queue.append((duration, fn))

    @property
    def busy(self) -> bool:
        return bool(self.queue) or self.current is not None or self.wait > 0 or \
            any(c.busy for c in self.all_cards())

    def all_cards(self):
        for s in self.seats:
            yield from s.cards
        yield from self.dealer_cards
        yield from self.leaving

    # ------------------------------------------------------------------ eventos -> animaciones
    def enqueue_events(self, events) -> None:
        table = self.table
        for ev in events:
            kind, seat, d = ev.kind, ev.seat, ev.data
            if kind == "round_start":
                self.push(0.0, lambda d=d: self.on_round_start(d))
            elif kind == "shuffle":
                self.push(0.9, self.on_shuffle)
            elif kind == "bet":
                amount = bet_amount(Action(d["level"]), self.seats[seat].chips)
                self.push(0.5, lambda s=seat, a=amount: self.on_bet(s, a))
            elif kind == "buy":
                level = table.hands[seat].level
                amount = bet_amount(level, self.seats[seat].chips, d["price"])
                self.push(0.7, lambda s=seat, d=d, a=amount: self.on_buy(s, d, a))
            elif kind == "card":
                self.push(0.42, lambda s=seat, d=d: self.on_card(s, d))
            elif kind == "action":
                if self.agents[seat] is not None:
                    self.stats[seat]["think"].append(d["seconds"])
                self.push(0.45, lambda s=seat, d=d: self.on_action(s, d))
            elif kind == "replace":
                self.push(0.9, lambda s=seat, d=d: self.on_replace(s, d))
            elif kind == "reveal":
                self.push(0.7, lambda d=d: self.on_reveal(d))
            elif kind == "payout":
                result = table.history[-1][seat]
                self.push(1.4, lambda s=seat, d=d, r=result: self.on_payout(s, d, r))

    def seat_slot(self, seat_idx: int | None, index: int, count: int) -> tuple[float, float]:
        if seat_idx is None:
            half, cx, y = 230, DEALER_CENTER[0], DEALER_CENTER[1]
        else:
            s = self.seats[seat_idx]
            half, cx, y = s.half, s.cx, HAND_Y
        step = min(CARD_W + 10, (2 * half - CARD_W - 30) / (count - 1)) if count > 1 else 0
        return cx + (index - (count - 1) / 2) * step, y

    def relayout(self, seat_idx: int | None, dur: float = 0.25) -> None:
        cards = self.dealer_cards if seat_idx is None else self.seats[seat_idx].cards
        for i, c in enumerate(cards):
            c.move_to(self.seat_slot(seat_idx, i, len(cards)), dur)

    def on_round_start(self, d) -> None:
        self.round_no = d["round"]
        self.round_over = False
        for s, chips in zip(self.seats, d["chips"]):
            s.chips = chips
            s.power, s.power_state, s.banner = None, "", None
        self.hole_peek, self.next_card = False, None

    def on_shuffle(self) -> None:
        self.res.play("cards/shuffle")
        self.shoe_shake = 0.9
        self.shoe_left = 312

    def on_bet(self, s: int, amount: int) -> None:
        self.seats[s].bet = amount
        self.res.play("chips/all_in" if self.table.hands[s].level == Action.BET_ALL_IN else "chips/bet")

    def on_buy(self, s: int, d, amount: int) -> None:
        seat = self.seats[s]
        seat.power, seat.bet = PowerUp(d["power_up"]), amount
        seat.power_state = ""
        self.res.play("chips/stack")
        self.floaters.append({"text": f"-{d['price']}", "pos": (seat.cx + 110, 584), "t": 0.0, "color": (255, 150, 130)})

    def on_card(self, s: int | None, d) -> None:
        cards = self.dealer_cards if s is None else self.seats[s].cards
        spr = CardSprite(self, d["card"], not d["hidden"], SHOE_ORIGIN)
        spr.alpha = 255
        cards.append(spr)
        self.shoe_left -= 1
        self.relayout(s, 0.38)
        self.res.play("cards/deal", 0.8)

    def on_action(self, s: int, d) -> None:
        seat = self.seats[s]
        act = d["action"]
        if act == "use_pu3":
            seat.power_state = "active"
            self.res.play("powerups/shield")
            self.add_fx("beer", (seat.cx + 110, 620))
        label = {"hit": "HIT", "stand": "STAND", "use_pu2": "SWAP!", "use_pu3": "SHIELD!"}[act]
        self.floaters.append({"text": label, "pos": (seat.cx, 535), "t": 0.0, "color": GOLD})
        if act == "hit":
            self.res.play("ui/click", 0.4)

    def on_replace(self, s: int, d) -> None:
        seat = self.seats[s]
        seat.power_state = "empty"
        old = seat.cards.pop()                                  # la carta actual se bota hacia el zapato
        if old.face_up:
            old.flip(False, 0.25)
        old.move_to(SHOE_ORIGIN, 0.55, 0.8)
        self.leaving.append(old)
        new = CardSprite(self, d["new"], True, SHOE_ORIGIN)     # y se saca una nueva del zapato
        seat.cards.append(new)
        self.shoe_left -= 1
        self.relayout(s, 0.5)
        self.res.play("powerups/swap")
        self.res.play("cards/discard", 0.7)
        self.add_fx("whisky", (seat.cx + 110, 620))

    def on_reveal(self, d) -> None:
        hole = self.dealer_cards[1]
        hole.value = d["card"]
        hole.flip(True, 0.6)
        self.hole_peek, self.next_card = False, None
        self.res.play("cards/flip")

    def on_payout(self, s: int, d, result) -> None:
        seat = self.seats[s]
        hand = self.table.hands[s].cards
        if is_bust(hand):
            name = "bust"
        elif result.outcome > 0:
            name = "blackjack" if is_natural(hand) and not self.table.hands[s].replaced else "win"
        elif result.outcome < 0:
            name = "lose"
        else:
            name = "push"
        self.record(s, result, name)
        seat.banner = (name, f"{d['delta']:+d}", 0.0)
        seat.chips = d["chips"] + d["reload"]
        seat.balance_flash = 1.0
        self.res.play(f"results/{name}")
        if d["delta"] > 0:
            self.res.play("chips/payout")
        if self.table.hands[s].power == PowerUp.SHIELD and self.table.hands[s].used:
            self.res.play("powerups/shield_end", 0.6)
        self.round_over = True

    def add_fx(self, drink: str, pos) -> None:
        self.fx.append({"drink": drink, "pos": pos, "t": 0.0})

    # ------------------------------------------------------------------ flujo de la partida
    def clear_table(self) -> None:
        """Las cartas vuelven al zapato y se retiran."""
        moved = False
        for c in list(self.all_cards()):
            if c.face_up:
                c.flip(False, 0.3)
            c.move_to(SHOE_ORIGIN, 0.55, 0.8)
            moved = True
        if moved:
            self.res.play("cards/discard")
        for s in self.seats:
            s.banner = None
        self.push(0.65 if moved else 0.0, self.drop_cards)

    def drop_cards(self) -> None:
        for s in self.seats:
            s.cards.clear()
        self.dealer_cards.clear()
        self.leaving.clear()

    def begin_round(self) -> None:
        t = self.table
        if t.finished:
            return
        self.clear_table()
        self.push(0.0, self._start)

    def _start(self) -> None:
        self.pre_buy, self.pre_done = None, False
        self.table.start_round()
        self.enqueue_events(self.table.events)
        self.seen_events = len(self.table.events)

    def do_step(self, action: Action, seconds: float = 0.0) -> None:
        t = self.table
        before = len(t.events)
        t.step(action, seconds=seconds)
        self.enqueue_events(t.events[before:])
        if t.phase is None:
            for seat, agent in enumerate(self.agents):
                if agent is not None:
                    agent.end_round(t.history[-1][seat].reward)

    def update_peek(self) -> None:
        t = self.table
        self.hole_peek, self.next_card = False, None
        if t.phase == Phase.PLAY and t.seat is not None and self.agents[t.seat] is None:
            obs = t.observation()
            if obs.hole_card is not None:
                self.hole_peek, self.next_card = True, obs.next_card

    def decide(self) -> None:
        """Se llama cuando no hay animaciones: el siguiente agente actúa o se esperan los botones."""
        t = self.table
        if t.phase is None:
            if t.finished or (self.limit and t.round >= self.limit):
                if self.after_round >= 1.2:
                    self.finish()
            elif not self.human:
                if self.after_round >= 1.0:
                    self.after_round = 0.0
                    self.begin_round()
            return
        seat = t.seat
        agent = self.agents[seat]
        if agent is None:
            if t.phase == Phase.BUY:
                # el humano ya eligió su power-up antes de apostar: la mesa recibe la compra ahora
                legal = t.legal_actions()
                self.do_step(self.pre_buy if self.pre_buy in legal else Action.BUY_NONE)
                return
            self.update_peek()
            return
        if self.think < 0.4:
            return
        self.think = 0.0
        obs, legal = t.observation(), t.legal_actions()
        from time import perf_counter
        start = perf_counter()
        action = agent.act(obs, legal)
        self.do_step(action, perf_counter() - start)

    def finish(self) -> None:
        if self.ending:
            return
        self.ending = True
        from ui.menus import EndScene
        t = self.table
        last = t.history[-1] if t.history else ()
        players = []
        for i, k in enumerate(self.kinds):
            st = self.stats[i]
            think = st["think"]
            players.append({**st, "name": AGENT_INFO[k][0], "chips": t.chips[i], "net": t.chips[i] - INITIAL_CHIPS,
                            "think": 1000 * sum(think) / len(think) if think else None})
        winner, limit_hit = t.winner, not t.finished
        if limit_hit and len(self.kinds) == 2 and t.chips[0] != t.chips[1]:
            winner = 0 if t.chips[0] > t.chips[1] else 1          # al llegar al límite gana quien tiene más fichas
        self.app.goto(EndScene(self.app, players, winner, t.round, limit_hit))

    # ------------------------------------------------------------------ eventos de entrada
    def can_buy_any(self) -> bool:
        t = self.table
        return t.cooldown[t.seat] == 0 and any(
            p in t.powers and can_buy(p, t.chips[t.seat], Action.BET_MIN) for p in PURCHASES.values())

    def human_buttons(self) -> list[ImageButton]:
        t = self.table
        if t.phase is None:
            if t.finished or self.round_no == 0:
                return []
            return [ImageButton(self.res, "buttons", "next", center=(640, 342), tag="next")]
        legal = t.legal_actions()
        names = {
            Action.BET_MIN: "bet_min", Action.BET_10: "bet_10", Action.BET_25: "bet_25", Action.BET_50: "bet_50",
            Action.BET_ALL_IN: "bet_all_in", Action.BUY_XRAY: "buy_xray", Action.BUY_REPLACE: "buy_swap",
            Action.BUY_SHIELD: "buy_shield", Action.BUY_NONE: "buy_none", Action.HIT: "hit", Action.STAND: "stand",
            Action.USE_REPLACE: "use_swap", Action.USE_SHIELD: "use_shield",
        }
        if t.phase == Phase.BET and not self.pre_done and self.can_buy_any():
            order = [Action.BUY_XRAY, Action.BUY_REPLACE, Action.BUY_SHIELD, Action.BUY_NONE]
            chips = t.chips[t.seat]
            legal = [a for a in order if a == Action.BUY_NONE or can_buy(PURCHASES[a], chips, Action.BET_MIN)]
        elif t.phase == Phase.BET:
            order = [Action.BET_MIN, Action.BET_10, Action.BET_25, Action.BET_50, Action.BET_ALL_IN]
            if self.pre_buy is not None:
                chips = t.chips[t.seat]
                legal = [a for a in order if can_buy(PURCHASES[self.pre_buy], chips, a)]
        elif t.phase == Phase.BUY:
            order = [Action.BUY_XRAY, Action.BUY_REPLACE, Action.BUY_SHIELD, Action.BUY_NONE]
        else:
            order = [Action.HIT, Action.STAND]
            hand = t.hands[t.seat]
            if hand.power == PowerUp.REPLACE:
                order.append(Action.USE_REPLACE)
            if hand.power == PowerUp.SHIELD:
                order.append(Action.USE_SHIELD)
        if t.phase == Phase.BET:
            return self.menu_buttons(order, legal, names)
        btns = [ImageButton(self.res, "buttons", names[a], tag=a, enabled=a in legal) for a in order]
        total = sum(b.rect.w for b in btns) + 16 * (len(btns) - 1)
        x = 640 - total // 2
        for b in btns:
            b.rect.topleft = (x, 310)
            x += b.rect.w + 16
        return btns

    def menu_buttons(self, order, legal, names) -> list:
        """Compra y apuesta: lista compacta en un panel lateral derecho, fuera de la zona de cartas."""
        t = self.table
        chips = t.chips[t.seat]
        x, y0, step = 205, 424, 44
        if order[0] in PURCHASES:
            self.menu_title = "POWER-UP"
            labels = {Action.BUY_XRAY: "X-Ray", Action.BUY_REPLACE: "Swap", Action.BUY_SHIELD: "Shield"}
            out = [DrinkChoice(self.res, a, names[a], labels[a], price(PURCHASES[a], chips), (x, y0 + i * step), a in legal)
                   for i, a in enumerate(order[:3])]
            out.append(TextChoice(self.res, Action.BUY_NONE, "No power-up", (x, y0 + 3 * step + 4)))
            return out
        self.menu_title = "BET"
        paid = price(PURCHASES[self.pre_buy], chips) if self.pre_buy else 0
        labels = {Action.BET_MIN: "Min", Action.BET_10: "10%", Action.BET_25: "25%", Action.BET_50: "50%",
                  Action.BET_ALL_IN: "All in"}
        return [ChipChoice(self.res, a, names[a], labels[a], bet_amount(a, chips, paid), (x, y0 + i * step), a in legal)
                for i, a in enumerate(order)]

    def refresh_buttons(self) -> None:
        t = self.table
        key = (t.phase, t.round, t.seat, self.pre_done, tuple(t.legal_actions()) if t.phase else None,
               t.turn if t.phase else None, len(t.hands[t.seat].cards) if t.phase and t.seat is not None and hasattr(t, "hands") else 0)
        want = self.human and not self.busy
        if not want:
            self.buttons, self.button_key = [], None
        elif key != self.button_key:
            self.buttons, self.button_key = self.human_buttons(), key

    def handle(self, ev) -> None:
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.leave()
                return
            if ev.key == pygame.K_SPACE and not self.human:
                self.toggle_pause()
            if self.human and self.buttons:
                keys = {pygame.K_h: Action.HIT, pygame.K_s: Action.STAND}
                for b in self.buttons:
                    if keys.get(ev.key) == b.tag and b.enabled:
                        self.press(b)
                        return
                if ev.key in (pygame.K_RETURN,) and any(b.tag == "next" for b in self.buttons):
                    self.press(self.buttons[0])
        if self.menu_btn.handle(ev):
            self.leave()
            return
        for b in self.spec:
            if b.handle(ev):
                self.spec_click(b.tag)
        for b in list(self.buttons):
            if b.handle(ev):
                self.press(b)
                break

    def leave(self) -> None:
        from ui.menus import ModeScene
        self.app.goto(ModeScene(self.app))

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        for b in self.spec:
            if b.tag == "pause":
                b.name = "spec_play" if self.paused else "spec_pause"

    def spec_click(self, tag: str) -> None:
        if tag == "pause":
            self.toggle_pause()
        elif tag == "faster":
            self.speed_i = min(len(self.SPEEDS) - 1, self.speed_i + 1)
        elif tag == "slower":
            self.speed_i = max(0, self.speed_i - 1)
        elif tag == "restart":
            self.app.goto(GameScene(self.app))

    def press(self, b: ImageButton) -> None:
        self.buttons, self.button_key = [], None
        t = self.table
        if b.tag == "next":
            self.begin_round()
        elif t.phase == Phase.BET and b.tag in (Action.BUY_NONE, *PURCHASES):
            # el power-up se elige antes de apostar; la mesa lo recibe justo después de la apuesta
            self.pre_done = True
            self.pre_buy = None if b.tag == Action.BUY_NONE else b.tag
            if self.pre_buy is not None:
                power = PURCHASES[self.pre_buy]
                seat = self.seats[t.seat]
                seat.power, seat.power_state = power, ""
                self.res.play("chips/stack")
                self.floaters.append({"text": f"-{price(power, t.chips[t.seat])}", "pos": (seat.cx + 110, 584),
                                      "t": 0.0, "color": (255, 150, 130)})
        else:
            self.do_step(b.tag)

    # ------------------------------------------------------------------ actualización
    def update(self, dt: float) -> None:
        if self.paused:
            self.think = 0.0
            return
        dt *= self.SPEEDS[self.speed_i]
        for c in self.all_cards():
            c.update(dt)
        self.leaving = [c for c in self.leaving if c.busy]
        for s in self.seats:
            if s.banner:
                n, txt, t = s.banner
                s.banner = (n, txt, t + dt)
            s.balance_flash = max(0.0, s.balance_flash - dt * 1.5)
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < 1.0]
        for f in self.fx:
            f["t"] += dt
        self.fx = [f for f in self.fx if f["t"] < 0.8]
        self.shoe_shake = max(0.0, self.shoe_shake - dt)
        # cola de pasos
        if self.wait > 0:
            self.wait -= dt
        if self.wait <= 0 and self.queue:
            duration, fn = self.queue.popleft()
            if fn:
                fn()
            self.wait = duration
        elif not self.queue and self.wait <= 0:
            if not any(c.busy for c in self.all_cards()):
                self.think += dt
                if self.table.phase is None:
                    self.after_round += dt
                self.decide()
        self.refresh_buttons()
        if self.human and self.table.phase is None and self.round_no == 0 and not self.busy:
            self.begin_round()            # primera ronda automática

    # ------------------------------------------------------------------ dibujo
    def draw(self, surf: pygame.Surface) -> None:
        res = self.res
        surf.blit(self.table_img, (0, 0))
        self.draw_dealer(surf)
        self.draw_shoe(surf)
        for s in self.seats:
            self.draw_seat(surf, s)
        for i, c in enumerate(self.dealer_cards):
            c.draw(surf, peek=self.hole_peek and i == 1)
        for c in self.leaving:
            c.draw(surf)
        for s in self.seats:
            for c in s.cards:
                c.draw(surf)
            self.draw_overlay(surf, s)
        self.draw_totals(surf)
        for f in self.fx:
            self.draw_fx(surf, f)
        for f in self.floaters:
            a = 255 - int(255 * f["t"] ** 2)
            txt = res.text("sans", 22, f["text"], f["color"], shadow=True)
            txt.set_alpha(a)
            surf.blit(txt, txt.get_rect(center=(f["pos"][0], f["pos"][1] - 40 * f["t"])))
        self.draw_controls(surf)
        info = res.text("sans", 15, f"ROUND {self.round_no}{f' / {self.limit}' if self.limit else ''}   SEED {self.seed}", (214, 200, 150))
        surf.blit(info, (66, 56))
        if self.paused:
            p = res.text("serif", 56, "PAUSED", GOLD, shadow=True)
            surf.blit(p, p.get_rect(center=(640, 252)))
        if self.hint:
            self.draw_hint(surf)

    def draw_hint(self, surf) -> None:
        """Texto de ayuda de la opción bajo el cursor. Con el menú lateral va justo debajo del panel."""
        font = self.res.font("sans", 16)
        if self.menu_rect is not None and self.buttons and not isinstance(self.buttons[0], ImageButton):
            width, x, y = self.menu_rect.width - 16, self.menu_rect.centerx, self.menu_rect.bottom + 8
        else:
            width, x, y = 700, 640, 290
        lines, cur = [], ""
        for word in self.hint.split():
            trial = f"{cur} {word}".strip()
            if font.size(trial)[0] <= width:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
        for i, line in enumerate(lines):
            h = self.res.text("sans", 16, line, (235, 225, 190), shadow=True)
            surf.blit(h, h.get_rect(midtop=(x, y + i * 20)))

    def draw_dealer(self, surf) -> None:
        res = self.res
        photo = res.image(f"dealers/{self.dealer_key}.png", (150, 150))
        surf.blit(photo, photo.get_rect(center=(170, 160)))
        plate = res.image("ui/plate_dealer.png")
        surf.blit(plate, plate.get_rect(center=(170, 252)))
        label = dict(DEALERS)[self.dealer_key]
        name = res.text("sans", 16, label, GOLD, shadow=True)
        surf.blit(name, name.get_rect(center=(170, 296)))

    def draw_shoe(self, surf) -> None:
        left = self.shoe_left
        pile = "pile_full" if left > 156 else "pile_half" if left > 78 else "pile_low"
        img = self.res.image(f"{self.deck}/{pile}.png", 0.5)
        dx = math.sin(self.shoe_shake * 40) * 4 * min(1.0, self.shoe_shake)
        surf.blit(img, img.get_rect(center=(1107 + dx, 200)))
        txt = self.res.text("sans", 14, f"{left} cards", (200, 190, 140))
        surf.blit(txt, txt.get_rect(center=(1107, 288)))
        if self.next_card is not None:
            t = self.res.text("sans", 15, f"NEXT CARD: {'A' if self.next_card == 1 else self.next_card}", (255, 120, 120), shadow=True)
            surf.blit(t, t.get_rect(center=(1107, 312)))

    def draw_seat(self, surf, s: Seat) -> None:
        res = self.res
        cx = s.cx
        panel = res.image("ui/panel_chips.png")
        px = cx - 285
        surf.blit(panel, (px, 584))
        flash = s.balance_flash
        color = (255, 255, 255) if flash == 0 else (130, 255, 150) if s.banner and s.banner[1].startswith("+") else (255, 140, 120)
        val = res.text("mono", 24, f"{s.chips:,}", color, shadow=True)
        surf.blit(val, val.get_rect(center=(px + 150, 627)))
        # avatar del agente
        info = AGENT_INFO[s.kind]
        if info[1]:
            ax = 100 if (len(self.seats) == 2 and s.index == 0) else 1060 if len(self.seats) == 2 else 990 if self.human else 290
            av = res.image(info[1], (96, 96))
            surf.blit(av, av.get_rect(center=(ax, 440)))
            nm = res.text("sans", 14, info[0], GOLD, shadow=True)
            surf.blit(nm, nm.get_rect(center=(ax, 508)))
        # apuesta en fichas
        if s.bet:
            bx = 930 if len(self.seats) == 1 else cx          # con un solo jugador las fichas se apilan a un costado
            self.draw_chips(surf, s.bet, (bx, 620))
            amt = res.text("mono", 15, str(s.bet), (255, 244, 200), shadow=True)
            pill = pygame.Surface((amt.get_width() + 12, amt.get_height() + 2), pygame.SRCALPHA)
            pygame.draw.rect(pill, (0, 0, 0, 150), pill.get_rect(), border_radius=8)
            surf.blit(pill, pill.get_rect(center=(bx, 592)))
            surf.blit(amt, amt.get_rect(center=(bx, 592)))
        # power-up
        if s.power:
            drink = DRINK[s.power]
            name = {"": f"{drink}_60", "empty": f"{drink}_empty_60", "active": "beer_active_60"}[s.power_state]
            img = res.image(f"powerups/{name}.png")
            surf.blit(img, img.get_rect(center=(cx + 110, 620)))

    def draw_chips(self, surf, amount: int, center) -> None:
        stacks = []
        left = amount
        for v in CHIP_VALUES:
            n, left = divmod(left, v)
            while n > 0:
                take = min(n, 10)
                stacks.append((v, take))
                n -= take
        stacks = stacks[:6]
        w = 46
        x = center[0] - (len(stacks) * w) / 2 + w / 2 - (0 if len(stacks) > 1 else 0)
        for v, n in stacks:
            img = self.res.image(f"chips/stack_{v}_{n}.png", 0.37)
            surf.blit(img, img.get_rect(midbottom=(x, center[1] + 28)))
            x += w

    def draw_overlay(self, surf, s: Seat) -> None:
        if not s.banner:
            return
        name, text, t = s.banner
        scale = 0.65 * (0.6 + 0.4 * ease(t / 0.25)) if t < 0.25 else 0.65
        img = self.res.image(f"ui/banner_{name}.png", scale)
        surf.blit(img, img.get_rect(center=(s.cx, HAND_Y - 2)))
        col = (140, 255, 160) if text.startswith("+") else (255, 150, 130) if text.startswith("-") else (240, 240, 240)
        d = self.res.text("mono", 24, text, col, shadow=True)
        box = pygame.Surface((d.get_width() + 24, d.get_height() + 4), pygame.SRCALPHA)
        pygame.draw.rect(box, (0, 0, 0, 170), box.get_rect(), border_radius=14)
        surf.blit(box, box.get_rect(center=(s.cx, HAND_Y + 58)))
        surf.blit(d, d.get_rect(center=(s.cx, HAND_Y + 58)))

    def draw_totals(self, surf) -> None:
        for s in self.seats:
            if s.cards:
                self.pill(surf, sum_hand([c.value for c in s.cards]), (s.cx + s.half - 30, 400))
        dc = self.dealer_cards
        if dc:
            hidden = len(dc) > 1 and not dc[1].face_up
            vals = [dc[0].value] + [c.value for c in dc[2:]] if hidden else [c.value for c in dc]
            self.pill(surf, sum_hand(vals), (640 + 230 + 22, 112))

    def pill(self, surf, total: int, pos) -> None:
        txt = self.res.text("mono", 20, str(total), (255, 255, 255) if total <= 21 else (255, 130, 120), shadow=True)
        box = pygame.Surface((max(40, txt.get_width() + 18), 30), pygame.SRCALPHA)
        pygame.draw.rect(box, (0, 0, 0, 160), box.get_rect(), border_radius=15)
        pygame.draw.rect(box, (*GOLD, 200), box.get_rect(), width=2, border_radius=15)
        surf.blit(box, box.get_rect(center=pos))
        surf.blit(txt, txt.get_rect(center=pos))

    def draw_fx(self, surf, f) -> None:
        sheet = self.res.image(f"powerups/{f['drink']}_fx.png")
        frame = min(7, int(f["t"] / 0.8 * 8))
        surf.blit(sheet.subsurface(pygame.Rect(frame * 128, 0, 128, 128)), (f["pos"][0] - 64, f["pos"][1] - 64))

    def backdrop(self, surf, rect: pygame.Rect) -> None:
        """Franja oscura detrás de los botones para que no se mezclen con el lema de la mesa."""
        veil = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(veil, (0, 20, 10, 150), veil.get_rect(), border_radius=18)
        surf.blit(veil, rect)

    def draw_menu_panel(self, surf) -> None:
        """Panel lateral translúcido detrás de la lista de compra o apuesta."""
        rows = [b for b in self.buttons if not isinstance(b, ImageButton)]
        top, bottom = rows[0].rect.top - 40, rows[-1].rect.bottom + 12
        rect = pygame.Rect(0, 0, 276, bottom - top)
        rect.midtop = (rows[0].rect.centerx, top)
        veil = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(veil, (0, 20, 10, 150), veil.get_rect(), border_radius=18)
        pygame.draw.rect(veil, (*GOLD, 150), veil.get_rect(), width=2, border_radius=18)
        surf.blit(veil, rect)
        self.menu_rect = rect
        title = self.res.text("sans", 14, self.menu_title, GOLD, shadow=True)
        surf.blit(title, title.get_rect(center=(rect.centerx, rect.top + 20)))

    def draw_controls(self, surf) -> None:
        if self.human:
            self.menu_rect = None
            if self.buttons and not isinstance(self.buttons[0], ImageButton):
                self.draw_menu_panel(surf)
            elif self.buttons and all(isinstance(b, ImageButton) for b in self.buttons):
                self.backdrop(surf, self.buttons[0].rect.unionall([b.rect for b in self.buttons]).inflate(32, 14))
            self.menu_btn.draw(surf)
            self.hint = ""
            for b in self.buttons:
                b.draw(surf)
                if b.hover and b.enabled:
                    self.hint = self.tooltip(b)
        else:
            self.menu_btn.draw(surf)
            for b in self.spec:
                b.draw(surf)
            sp = self.res.text("mono", 16, f"x{self.SPEEDS[self.speed_i]:g}", GOLD, shadow=True)
            surf.blit(sp, sp.get_rect(midright=(986, 632)))

    def tooltip(self, b: ImageButton) -> str:
        t = self.table
        chips = t.chips[t.seat] if t.seat is not None else 0
        a = b.tag
        if t.phase == Phase.BET and isinstance(a, Action) and a not in PURCHASES and a != Action.BUY_NONE:
            return f"Bet {bet_amount(a, chips, price(PURCHASES[self.pre_buy], chips) if self.pre_buy else 0)} chips"
        if t.phase in (Phase.BET, Phase.BUY) and a in (Action.BUY_XRAY, Action.BUY_REPLACE, Action.BUY_SHIELD):
            p = {Action.BUY_XRAY: PowerUp.XRAY, Action.BUY_REPLACE: PowerUp.REPLACE, Action.BUY_SHIELD: PowerUp.SHIELD}[a]
            what = {PowerUp.XRAY: "See the hole card and the next card", PowerUp.REPLACE: "Swap your last card for a new one",
                    PowerUp.SHIELD: "Lose only half if you lose the hand"}[p]
            return f"{POWER_NAME[p]} costs {price(p, chips)}. {what}"
        return ""
