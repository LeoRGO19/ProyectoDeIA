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
                from ui.game import GameScene
                self.app.goto(GameScene(self.app))

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        for c in self.cards:
            c.draw(surf)


class EndScene(Scene):
    """Resultados finales. rows: una lista de (nombre, avatar, datos) por jugador."""

    def __init__(self, app, players: list[dict], winner: int | None) -> None:
        super().__init__(app)
        self.bg = self.res.background("screens/end_bg.png")
        self.players, self.winner = players, winner
        self.time = 0.0

    def handle(self, ev) -> None:
        if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            if self.time > 0.4:
                self.app.goto(ModeScene(self.app))

    def update(self, dt: float) -> None:
        self.time += dt

    def draw(self, surf) -> None:
        surf.blit(self.bg, (0, 0))
        if len(self.players) > 1:
            banner = "banner_draw" if self.winner is None else "banner_winner"
            surf.blit(self.res.image(f"ui/{banner}.png", 0.75), (490, 196))
        panel = self.res.image("screens/end_panel.png")
        px, py = (260, 318)
        surf.blit(panel, (px, py))
        rows = ("chips", "net", "won", "lost", "broke")
        for col, p in enumerate(self.players):
            x0 = px + (290 if col == 0 else 520)
            head = self.res.text("sans", 16, p["name"], GOLD)
            surf.blit(head, head.get_rect(center=(x0 + 100, py + 30)))
            for r, key in enumerate(rows):
                val = p[key]
                txt = f"{val:+d}" if key == "net" else str(val)
                t = self.res.text("mono", 18, txt, (246, 236, 208))
                surf.blit(t, t.get_rect(center=(x0 + 100, py + 74 + 56 * r)))
        if len(self.players) == 1:
            msg = "You went broke. The house wins" if self.players[0]["chips"] < 10 else "Thanks for playing"
        elif self.winner is not None:
            msg = f"{self.players[self.winner]['name']} outlasted the other gambler"
        else:
            msg = "Nobody beat the house"
        t = self.res.text("sans", 20, msg, GOLD)
        surf.blit(t, t.get_rect(center=(640, 300)))
