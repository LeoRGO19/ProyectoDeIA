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


class Choice:
    """Elemento clicable dibujado por código (fichas de apuesta, tragos). Misma interfaz que ImageButton."""

    def __init__(self, res, tag, center, size, enabled=True):
        self.res, self.tag, self.enabled = res, tag, enabled
        self.rect = pygame.Rect(0, 0, *size)
        self.rect.center = center
        self.hover = False
        self.down = False

    def update_hover(self) -> None:
        inside = self.enabled and self.rect.collidepoint(mouse_pos()) and pygame.mouse.get_focused()
        if inside and not self.hover:
            self.res.play("ui/hover", 0.5)
        self.hover = bool(inside)
        if not pygame.mouse.get_pressed()[0]:
            self.down = False

    def handle(self, ev) -> bool:
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.enabled and self.rect.collidepoint(ev.pos):
            self.down = True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            was, self.down = self.down, False
            if was and self.enabled and self.rect.collidepoint(ev.pos):
                self.res.play("ui/click")
                return True
        return False

    def lift(self) -> int:
        return 0 if not self.enabled else 4 if self.down else -10 if self.hover else 0

    def glow(self, surf, center, radius) -> None:
        if self.hover:
            g = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            for r in range(radius, 0, -3):
                pygame.draw.circle(g, (255, 220, 120, int(90 * (1 - r / radius) ** 1.5)), (radius, radius), r)
            surf.blit(g, g.get_rect(center=center))


class RowChoice(Choice):
    """Fila compacta de un menú lateral: icono a la izquierda, nombre y valor a la derecha."""
    ROW = (240, 42)

    def row_bg(self, surf) -> None:
        self.update_hover()
        if self.hover or self.down:
            veil = pygame.Surface(self.rect.size, pygame.SRCALPHA)
            pygame.draw.rect(veil, (222, 196, 120, 70), veil.get_rect(), border_radius=14)
            pygame.draw.rect(veil, (222, 196, 120, 230), veil.get_rect(), width=2, border_radius=14)
            surf.blit(veil, self.rect)

    def icon(self, surf, img) -> None:
        if not self.enabled:
            img = img.copy()
            img.fill((90, 90, 90, 255), special_flags=pygame.BLEND_RGBA_MULT)
            img.set_alpha(150)
        surf.blit(img, img.get_rect(center=(self.rect.left + 26, self.rect.centery)))

    def texts(self, surf, label: str, value: str, value_color) -> None:
        col = (246, 236, 208) if self.enabled else (130, 130, 130)
        t = self.res.text("sans", 16, label, col, shadow=True)
        surf.blit(t, t.get_rect(midleft=(self.rect.left + 58, self.rect.centery)))
        v = self.res.text("mono", 18, value, value_color if self.enabled else (210, 110, 100), shadow=True)
        surf.blit(v, v.get_rect(midright=(self.rect.right - 12, self.rect.centery)))


class ChipChoice(RowChoice):
    """Apuesta: ficha, nombre e importe."""
    CHIP = {"bet_min": 10, "bet_10": 50, "bet_25": 100, "bet_50": 500, "bet_all_in": 1000}

    def __init__(self, res, tag, name, label, amount, center, enabled=True):
        super().__init__(res, tag, center, self.ROW, enabled)
        self.name, self.label, self.amount = name, label, amount

    def draw(self, surf) -> None:
        self.row_bg(surf)
        self.icon(surf, self.res.image(f"chips/chip_{self.CHIP[self.name]}.png", (36, 36)))
        self.texts(surf, self.label, str(self.amount), (222, 196, 120))


class DrinkChoice(RowChoice):
    """Power-up: vaso, nombre y precio."""
    DRINK = {"buy_xray": "vodka", "buy_swap": "whisky", "buy_shield": "beer"}

    def __init__(self, res, tag, name, label, cost, center, enabled=True):
        super().__init__(res, tag, center, self.ROW, enabled)
        self.name, self.label, self.cost = name, label, cost

    def draw(self, surf) -> None:
        self.row_bg(surf)
        drink = self.DRINK[self.name]
        self.icon(surf, self.res.image(f"powerups/{drink}_60.png", (40, 40)))
        self.texts(surf, self.label, str(self.cost), (222, 196, 120))


class TextChoice(Choice):
    """Opción discreta de texto (por ejemplo «No power-up»)."""

    def __init__(self, res, tag, label, center):
        super().__init__(res, tag, center, (240, 34))
        self.label = label

    def draw(self, surf) -> None:
        self.update_hover()
        t = self.res.text("sans", 15, self.label, (246, 236, 208) if self.hover else (190, 180, 150), shadow=True)
        if self.hover:
            veil = pygame.Surface(self.rect.size, pygame.SRCALPHA)
            pygame.draw.rect(veil, (222, 196, 120, 70), veil.get_rect(), border_radius=14)
            surf.blit(veil, self.rect)
        surf.blit(t, t.get_rect(center=self.rect.center))
