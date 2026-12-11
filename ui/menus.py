"""Ventanas previas a la mesa: intro, modo, baraja, crupier y resultados finales."""
from __future__ import annotations

import pygame

from ui.app import DEALERS, DECKS, MODES, Scene
from ui.resources import GOLD, H, W, mouse_pos
from ui.widgets import ImageToggle

CRAWL_TEXT = ("In a galaxy far, far away, there were two drunken gamblers, who have more in common than they think. "
              "But who will be better? Who can beat the house?")


def wrap(font: pygame.font.Font, text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if font.size(trial)[0] <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + [cur]


YELLOW = (255, 214, 0)


def tracked(font: pygame.font.Font, text: str, tracking: int, color=YELLOW) -> pygame.Surface:
    """Texto con espacio extra entre letras."""
    glyphs = [font.render(ch, True, color) for ch in text]
    width = sum(g.get_width() for g in glyphs) + tracking * (len(glyphs) - 1)
    out = pygame.Surface((max(1, width), font.get_height()), pygame.SRCALPHA)
    x = 0
    for g in glyphs:
        out.blit(g, (x, 0))
        x += g.get_width() + tracking
    return out


class IntroScene(Scene):
    """Título que se aleja y luego el texto que avanza en perspectiva, como en Star Wars.
    Solo Enter lo salta."""
    HORIZON, SPEED, DEPTH = 30, 115.0, 760.0
    SIZE, TRACK, WIDTH, LINE_H = 50, 6, 940, 92
    TITLE_TIME = 5.0
    HEADER = ("EPISODE I", "THE DRUNKEN GAMBLERS")

    def __init__(self, app) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/intro_bg.png")
        self.font = self.res.font("crawl", self.SIZE)
        self.lines = self.build_lines()
        big = self.res.font("crawl", 150)
        self.title = tracked(big, "BLACKJACK", 14)
        small = self.res.font("crawl", 44)
        self.subtitle = tracked(small, "THE AI IS TAKING MY JOB", 10)
        self.hint = self.res.text("sans", 15, "Press Enter to skip", (190, 190, 190))
        self.time = 0.0
        self.scroll = -120.0
        self.cache: dict[tuple[int, int, int], pygame.Surface] = {}

    def build_lines(self) -> list[pygame.Surface]:
        font, track = self.font, self.TRACK
        width_of = lambda w: tracked(font, w, track).get_width()
        space = font.size(" ")[0] + track
        words, rows, cur = CRAWL_TEXT.upper().split(), [], []
        for w in words:
            trial = cur + [w]
            if sum(width_of(x) for x in trial) + space * (len(trial) - 1) <= self.WIDTH or not cur:
                cur = trial
            else:
                rows.append(cur)
                cur = [w]
        rows.append(cur)
        out: list[pygame.Surface] = []
        for text in self.HEADER:
            line = pygame.Surface((self.WIDTH, font.get_height()), pygame.SRCALPHA)
            surf = tracked(font, text, track)
            line.blit(surf, ((self.WIDTH - surf.get_width()) // 2, 0))
            out.append(line)
        out.append(pygame.Surface((self.WIDTH, font.get_height()), pygame.SRCALPHA))     # línea en blanco
        for i, row in enumerate(rows):
            line = pygame.Surface((self.WIDTH, font.get_height()), pygame.SRCALPHA)
            surfs = [tracked(font, w, track) for w in row]
            used = sum(s.get_width() for s in surfs)
            gap = (self.WIDTH - used) / (len(surfs) - 1) if len(surfs) > 1 and i < len(rows) - 1 else space
            x = 0.0
            for sf in surfs:                         # justificado, salvo la última línea
                line.blit(sf, (int(x), 0))
                x += sf.get_width() + gap
            out.append(line)
        return out

    def handle(self, ev) -> None:
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.leave()

    def leave(self) -> None:
        self.app.goto(ModeScene(self.app))

    def update(self, dt: float) -> None:
        self.time += dt
        if self.time > self.TITLE_TIME - 2.5:
            self.scroll += self.SPEED * dt
        last_u = self.scroll - (len(self.lines) - 1) * self.LINE_H
        if self.time > self.TITLE_TIME and self.scale(last_u) < 0.34:
            self.leave()

    def scale(self, u: float) -> float:
        return 1.0 / (1.0 + max(u, -self.DEPTH * 0.9) / self.DEPTH)

    def draw_title(self, surf) -> None:
        p = self.time / self.TITLE_TIME
        if p >= 1.0:
            return
        k = 1.0 - ease(p)
        scale = 0.05 + 0.95 * k * k
        alpha = int(255 * min(1.0, (1.0 - p) * 3.0))
        cy = 300 - 120 * ease(p)
        for img, dy in ((self.title, 0), (self.subtitle, 150)):
            w, h = max(2, int(img.get_width() * scale)), max(2, int(img.get_height() * scale))
            sc = pygame.transform.smoothscale(img, (w, h))
            sc.set_alpha(alpha)
            surf.blit(sc, sc.get_rect(center=(W / 2, cy + dy * scale)))

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        self.draw_title(surf)
        bottom = H - 130
        for i, line in enumerate(self.lines):
            u = self.scroll - i * self.LINE_H
            s = self.scale(u)
            y = self.HORIZON + (bottom - self.HORIZON) * s
            if s < 0.3 or y > H + 80:
                continue
            w = max(1, int(line.get_width() * s))
            h = max(1, int((bottom - self.HORIZON) * s * s / self.DEPTH * line.get_height()))
            key = (i, w, h)
            if key not in self.cache:
                if len(self.cache) > 400:
                    self.cache.clear()
                self.cache[key] = pygame.transform.smoothscale(line, (w, h))
            img = self.cache[key].copy()
            img.set_alpha(int(255 * min(1.0, (s - 0.3) / 0.25)))
            surf.blit(img, (W / 2 - w / 2, y - h))
        surf.blit(self.hint, (W - self.hint.get_width() - 40, H - 52))


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class ModeScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/mode_bg.png")
        self.cards = []
        for i, name in enumerate(MODES):
            c = ImageToggle(self.res, f"screens/mode_{name}_normal.png", f"screens/mode_{name}_selected.png",
                            (230 + 273 * i, 375), name)
            self.cards.append(c)

    def handle(self, ev) -> None:
        for c in self.cards:
            if c.handle(ev):
                self.app.settings.mode = c.tag
                self.app.goto(DeckScene(self.app))

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        for c in self.cards:
            c.draw(surf)


class DeckScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/deck_bg.png")
        self.index = next(i for i, (k, _) in enumerate(DECKS) if k == app.settings.deck)
        self.left = pygame.Rect(0, 0, 64, 64)
        self.left.center = (400, 400)
        self.right = pygame.Rect(0, 0, 64, 64)
        self.right.center = (880, 400)
        self.hover = None
        self.frame = pygame.Rect(0, 0, 300, 400)
        self.frame.center = (640, 400)

    def move(self, step: int) -> None:
        self.index = (self.index + step) % len(DECKS)
        self.res.play("ui/scroll")

    def choose(self) -> None:
        self.app.settings.deck = DECKS[self.index][0]
        self.res.play("ui/confirm")
        self.app.goto(DealerScene(self.app))

    def handle(self, ev) -> None:
        if ev.type == pygame.MOUSEMOTION:
            self.hover = "left" if self.left.collidepoint(ev.pos) else "right" if self.right.collidepoint(ev.pos) else None
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            if self.left.collidepoint(ev.pos):
                self.move(-1)
            elif self.right.collidepoint(ev.pos):
                self.move(1)
            elif self.frame.collidepoint(ev.pos):
                self.choose()
        elif ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_LEFT:
                self.move(-1)
            elif ev.key == pygame.K_RIGHT:
                self.move(1)
            elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.choose()
            elif ev.key == pygame.K_ESCAPE:
                self.app.goto(ModeScene(self.app))

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        folder, name = DECKS[self.index]
        surf.blit(self.res.image("screens/deck_frame.png"), self.frame)
        box = self.res.image(f"{folder}/box.png")
        surf.blit(box, box.get_rect(center=self.frame.center))
        pos, focus = mouse_pos(), pygame.mouse.get_focused()
        for side, rect in (("left", self.left), ("right", self.right)):
            state = "hover" if focus and rect.collidepoint(pos) else "normal"
            surf.blit(self.res.image(f"screens/arrow_{side}_{state}.png"), rect)
        title = self.res.text("serif", 34, name, GOLD, shadow=True)
        surf.blit(title, title.get_rect(center=(640, 628)))
        hint = self.res.text("sans", 15, f"{self.index + 1} / {len(DECKS)}   Click the box or press Enter to choose", (200, 200, 190))
        surf.blit(hint, hint.get_rect(center=(640, 662)))


class DealerScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/dealer_bg.png")
        self.cards = []
        for i, (key, _) in enumerate(DEALERS):
            c = ImageToggle(self.res, f"dealers/card_{key}_normal.png", f"dealers/card_{key}_selected.png",
                            (350 + 290 * i, 385), key)
            self.cards.append(c)

    def handle(self, ev) -> None:
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self.app.goto(DeckScene(self.app))
        for c in self.cards:
            if c.handle(ev):
                self.app.settings.dealer = c.tag
                if self.app.settings.rounds_preset:
                    from ui.game import GameScene
                    self.app.goto(GameScene(self.app))
                else:
                    self.app.goto(LimitScene(self.app))

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        for c in self.cards:
            c.draw(surf)


class LimitScene(Scene):
    """Se escribe por teclado cuántas manos se juegan antes de mostrar las estadísticas finales."""
    MAX_DIGITS = 5

    def __init__(self, app) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/limit_bg.png")
        self.text = ""
        self.time = 0.0
        self.shake = 0.0

    def update(self, dt: float) -> None:
        self.time += dt
        self.shake = max(0.0, self.shake - dt)

    def confirm(self) -> None:
        value = int(self.text) if self.text else 0
        if self.text and value < 1:
            self.shake = 0.3                      # 0 no es un límite válido
            self.res.play("ui/error")
            return
        self.res.play("ui/confirm")
        self.app.settings.rounds = value or None  # vacío = sin límite
        from ui.game import GameScene
        self.app.goto(GameScene(self.app))

    def handle(self, ev) -> None:
        if ev.type != pygame.KEYDOWN:
            return
        if ev.key == pygame.K_ESCAPE:
            self.app.goto(DealerScene(self.app))
        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.confirm()
        elif ev.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1]
        elif ev.unicode.isdigit() and len(self.text) < self.MAX_DIGITS:
            self.text += ev.unicode
            self.res.play("ui/click", 0.4)

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        box = pygame.Rect(0, 0, 420, 120)
        box.center = (640, 360)
        box.x += int(6 * self.shake / 0.3 * (1 if int(self.time * 40) % 2 else -1))
        shadow = pygame.Surface((box.w + 16, box.h + 16), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=24)
        surf.blit(shadow, (box.x - 4, box.y + 4))
        field = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.rect(field, (16, 10, 5, 245), field.get_rect(), border_radius=20)
        pygame.draw.rect(field, (*GOLD, 255), field.get_rect(), width=3, border_radius=20)
        surf.blit(field, box)
        if self.text:
            num = self.res.text("mono", 64, self.text, (246, 236, 208), shadow=True)
        else:
            num = self.res.text("sans", 30, "NO LIMIT", (150, 140, 110))
        rect = num.get_rect(center=box.center)
        surf.blit(num, rect)
        if int(self.time * 2) % 2 == 0:                     # cursor parpadeante
            x = rect.right + 6 if self.text else box.centerx - 4
            pygame.draw.rect(surf, GOLD, (x, box.centery - 30, 4, 60))
        t = self.res.text("sans", 18, "Enter a number and press Enter", (235, 225, 190))
        surf.blit(t, t.get_rect(center=(640, 460)))


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "-"


def count_pct(n: int, d: int) -> str:
    return f"{n} ({pct(n, d)})"


class EndScene(Scene):
    """Estadísticas finales por jugador, en tres bloques: resultados, apuestas y power-ups."""

    def __init__(self, app, players: list[dict], winner: int | None, rounds: int = 0, limit_hit: bool = False) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/end_bg.png")
        self.players, self.winner = players, winner
        self.rounds, self.limit_hit = rounds, limit_hit
        self.time = 0.0

    def handle(self, ev) -> None:
        if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            if self.time > 0.4:
                self.app.goto(ModeScene(self.app))

    def update(self, dt: float) -> None:
        self.time += dt

    def blocks(self) -> list[tuple[str, list[tuple[str, list[str]]]]]:
        P = self.players
        n = lambda p: p["played"]
        return [
            ("RESULTS", [
                ("Final chips", [str(p["chips"]) for p in P]),
                ("Net result", [f"{p['net']:+d}" for p in P]),
                ("Hands played", [str(n(p)) for p in P]),
                ("Won", [count_pct(p["won"], n(p)) for p in P]),
                ("Lost", [count_pct(p["lost"], n(p)) for p in P]),
                ("Pushes", [count_pct(p["push"], n(p)) for p in P]),
                ("Blackjacks", [count_pct(p["bj"], n(p)) for p in P]),
                ("Busts", [count_pct(p["bust"], n(p)) for p in P]),
                ("Avg decision", [f"{p['think']:.2f} ms" if p["think"] is not None else "-" for p in P]),
            ]),
            ("BETS", [(label, [count_pct(p["bets"][key], n(p)) for p in P]) for key, label in
                      (("bet_min", "Minimum"), ("bet_10", "10%"), ("bet_25", "25%"), ("bet_50", "50%"),
                       ("bet_all_in", "All in"))]),
            ("POWER-UPS", [
                ("Bought", [count_pct(p["bought"], n(p)) for p in P]),
                ("X-Ray", [str(p["pu"]["xray"]) for p in P]),
                ("Swap", [str(p["pu"]["swap"]) for p in P]),
                ("Shield", [str(p["pu"]["shield"]) for p in P]),
                ("Used", [str(p["used"]) for p in P]),
                ("Chips spent", [str(p["spent"]) for p in P]),
            ]),
        ]

    def draw_block(self, surf, rect: pygame.Rect, title: str, rows) -> None:
        res = self.res
        shadow = pygame.Surface((rect.w + 12, rect.h + 12), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=20)
        surf.blit(shadow, (rect.x - 2, rect.y + 4))
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        for row in range(rect.h):
            k = row / rect.h
            pygame.draw.line(panel, (int(96 * (1 - k) + 58 * k), int(62 * (1 - k) + 36 * k), int(32 * (1 - k) + 18 * k)),
                             (0, row), (rect.w, row))
        mask = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=18)
        panel.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        pygame.draw.rect(panel, (*GOLD, 255), panel.get_rect(), width=3, border_radius=18)
        surf.blit(panel, rect)
        t = res.text("sans", 17, title, GOLD, shadow=True)
        surf.blit(t, t.get_rect(center=(rect.centerx, rect.top + 24)))
        count = len(self.players)
        label_w = 120
        col_w = (rect.w - label_w - 24) // count
        for i, p in enumerate(self.players):                       # nombres de los jugadores
            x = rect.left + label_w + 12 + col_w * i + col_w // 2
            hdr = res.text("sans", 13, p["name"], (246, 236, 208))
            surf.blit(hdr, hdr.get_rect(center=(x, rect.top + 54)))
        pygame.draw.line(surf, (*GOLD, 120), (rect.left + 16, rect.top + 68), (rect.right - 16, rect.top + 68), 1)
        y = rect.top + 88
        for label, values in rows:
            lab = res.text("sans", 14, label, (222, 196, 120))
            surf.blit(lab, lab.get_rect(midleft=(rect.left + 18, y)))
            for i, v in enumerate(values):
                x = rect.left + label_w + 12 + col_w * i + col_w // 2
                box = pygame.Rect(0, 0, col_w - 8, 24)
                box.center = (x, y)
                pygame.draw.rect(surf, (16, 10, 5), box, border_radius=8)
                txt = res.text("mono", 14, v, (246, 236, 208))
                surf.blit(txt, txt.get_rect(center=box.center))
            y += 30

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        res = self.res
        if len(self.players) > 1:
            banner = "banner_draw" if self.winner is None else "banner_winner"
            surf.blit(res.image(f"ui/{banner}.png", 0.55), res.image(f"ui/{banner}.png", 0.55).get_rect(center=(640, 218)))
        if len(self.players) == 1:
            msg = "You went broke. The house wins" if self.players[0]["chips"] < 100 else f"Thanks for playing: {self.rounds} hands"
        elif self.winner is not None and self.limit_hit:
            msg = f"{self.players[self.winner]['name']} finished with more chips after {self.rounds} hands"
        elif self.winner is not None:
            msg = f"{self.players[self.winner]['name']} outlasted the other gambler"
        else:
            msg = "Nobody beat the house"
        t = res.text("sans", 18, msg, GOLD)
        surf.blit(t, t.get_rect(center=(640, 262)))
        blocks = self.blocks()
        width = 350 if len(self.players) > 1 else 330
        gap = 24
        x0 = 640 - (3 * width + 2 * gap) // 2
        for i, (title, rows) in enumerate(blocks):
            rect = pygame.Rect(x0 + i * (width + gap), 292, width, 88 + 30 * 8 + 28)
            self.draw_block(surf, rect, title, rows)
