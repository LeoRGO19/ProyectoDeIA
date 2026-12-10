"""Botones con imagen y cuatro estados."""
from __future__ import annotations

import pygame

from ui.resources import mouse_pos


class ImageButton:
    """Usa assets/<folder>/<name>_<normal|hover|pressed|disabled>.png"""

    def __init__(self, res, folder: str, name: str, center=None, topleft=None, tag=None, enabled=True, scale=1.0):
        self.res, self.tag, self.enabled = res, tag if tag is not None else name, enabled
        self.folder, self.name, self.scale = folder, name, scale
        self.rect = self.img("normal").get_rect()
        if center:
            self.rect.center = center
        if topleft:
            self.rect.topleft = topleft
        self.hover = False
        self.down = False

    def img(self, state: str) -> pygame.Surface:
        return self.res.image(f"{self.folder}/{self.name}_{state}.png", None if self.scale == 1.0 else self.scale)

    def hit(self, pos) -> bool:
        # la zona de clic es la cara del botón, sin el borde de sombra
        return self.enabled and self.rect.collidepoint(pos)

    def handle(self, ev) -> bool:
        """Devuelve True cuando se hace clic."""
        if ev.type == pygame.MOUSEMOTION:
            now = self.hit(ev.pos)
            if now and not self.hover:
                self.res.play("ui/hover", 0.5)
            self.hover = now
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.hit(ev.pos):
            self.down = True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            was, self.down = self.down, False
            if was and self.hit(ev.pos):
                self.res.play("ui/click")
                return True
        return False

    def draw(self, surf: pygame.Surface) -> None:
        inside = self.hit(mouse_pos()) and pygame.mouse.get_focused()
        if inside != self.hover and inside:
            self.res.play("ui/hover", 0.5)
        self.hover = inside
        if not pygame.mouse.get_pressed()[0]:
            self.down = False
        if not self.enabled:
            state = "disabled"
        elif self.down:
            state = "pressed"
        elif self.hover:
            state = "hover"
        else:
            state = "normal"
        surf.blit(self.img(state), self.rect)


class ImageToggle:
    """Imagen simple clicable con estado seleccionado (tarjetas de modo y de crupier)."""

    def __init__(self, res, normal: str, selected: str, center, tag):
        self.res, self.normal, self.selected, self.tag = res, normal, selected, tag
        self.rect = res.image(normal).get_rect(center=center)
        self.hover = False
        self.is_selected = False

    def handle(self, ev) -> bool:
        if ev.type == pygame.MOUSEMOTION:
            now = self.rect.collidepoint(ev.pos)
            if now and not self.hover:
                self.res.play("ui/hover", 0.5)
            self.hover = now
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.rect.collidepoint(ev.pos):
            self.res.play("ui/click")
            return True
        return False

    def draw(self, surf: pygame.Surface) -> None:
        inside = self.rect.collidepoint(mouse_pos()) and pygame.mouse.get_focused()
        if inside and not self.hover:
            self.res.play("ui/hover", 0.5)
        self.hover = inside
        img = self.res.image(self.selected if (self.is_selected or self.hover) else self.normal)
        r = img.get_rect(center=self.rect.center)
        if self.hover and not self.is_selected:
            r.y -= 4
        surf.blit(img, r)
