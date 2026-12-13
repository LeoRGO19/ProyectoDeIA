"""Ventana principal: escenas, transiciones y ajustes elegidos en los menús."""
from __future__ import annotations

from dataclasses import dataclass

import pygame

from ui.resources import H, W, Resources, set_view

DECKS = [("mazo1", "LANGUAGES"), ("mazo2", "VIDEO GAMES"), ("mazo3", "VICTORIAN"), ("mazo4", "LINUX")]
DEALERS = [("linus", "LINUS"), ("julio", "PROFE JULIO"), ("pepe", "PROFE PEPE")]
MODES = ("you", "monte_carlo", "planner", "both")


@dataclass
class Settings:
    mode: str = "both"
    deck: str = "mazo3"          # Victorian si no se elige otro
    dealer: str = "linus"        # Linus si no se elige otro
    seed: int | None = None
    rounds: int | None = None    # límite de manos; None = hasta que alguien se arruine
    rounds_preset: bool = False  # el límite vino de la línea de comandos: no se pregunta


class Scene:
    def __init__(self, app: "App") -> None:
        self.app, self.res = app, app.res

    def handle(self, ev: pygame.event.Event) -> None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, surf: pygame.Surface) -> None: ...


class App:
    def __init__(self, *, headless: bool = False) -> None:
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            pass
        self.window = pygame.display.set_mode((W, H), pygame.RESIZABLE)
        self.screen = pygame.Surface((W, H))        # lienzo fijo de 1280x720; se escala a la ventana
        self.fullscreen = False
        pygame.display.set_caption("Blackjack: The AI is taking my job")
        self.res = Resources()
        self.settings = Settings()
        self.clock = pygame.time.Clock()
        self.scene: Scene | None = None
        self.pending: Scene | None = None
        self.fade = 0.0           # 0 = visible, 1 = negro
        self.fading_out = False
        self.running = True
        self.res.start_music()

    def goto(self, scene: Scene) -> None:
        """Cambia de escena con un fundido corto."""
        if self.scene is None:
            self.scene = scene
            return
        self.pending, self.fading_out = scene, True

    def run(self, first: Scene) -> None:
        self.goto(first)
        while self.running:
            dt = min(self.clock.tick(60) / 1000.0, 0.05)
            for ev in pygame.event.get():
                if hasattr(ev, "pos"):
                    ev.pos = self.to_canvas(ev.pos)
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                    self.toggle_fullscreen()
                elif ev.type == pygame.QUIT:
                    self.running = False
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_m:
                    self.res.toggle_music()
                elif not self.fading_out:
                    self.scene.handle(ev)
            self.step(dt)
            self.scene.draw(self.screen)
            self.draw_fade()
            self.present()
        pygame.quit()

    def step(self, dt: float) -> None:
        self.scene.update(dt)
        if self.fading_out:
            self.fade = min(1.0, self.fade + dt / 0.22)
            if self.fade >= 1.0:
                self.scene, self.pending, self.fading_out = self.pending, None, False
        elif self.fade > 0:
            self.fade = max(0.0, self.fade - dt / 0.22)

    def draw_fade(self) -> None:
        if self.fade > 0:
            veil = pygame.Surface((W, H))
            veil.set_alpha(int(255 * self.fade))
            self.screen.blit(veil, (0, 0))

    # ---- ventana adaptable
    def layout(self) -> tuple[float, float, float]:
        ww, wh = self.window.get_size()
        scale = min(ww / W, wh / H)
        return scale, (ww - W * scale) / 2, (wh - H * scale) / 2

    def to_canvas(self, pos) -> tuple[int, int]:
        scale, ox, oy = self.layout()
        return int((pos[0] - ox) / scale), int((pos[1] - oy) / scale)

    def present(self) -> None:
        scale, ox, oy = self.layout()
        set_view(scale, ox, oy)
        self.window = pygame.display.get_surface()
        self.window.fill((0, 0, 0))
        size = (max(1, round(W * scale)), max(1, round(H * scale)))
        frame = self.screen if size == (W, H) else pygame.transform.smoothscale(self.screen, size)
        self.window.blit(frame, (round(ox), round(oy)))
        pygame.display.flip()

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode((W, H), pygame.RESIZABLE)
