"""Carga y caché de imágenes, fuentes y sonidos de la carpeta assets/."""
from __future__ import annotations

import random
from pathlib import Path

import pygame

ASSETS = Path(__file__).resolve().parent.parent / "assets"
W, H = 1280, 720

_view = {"scale": 1.0, "ox": 0.0, "oy": 0.0}


def mouse_pos() -> tuple[int, int]:
    """Posición del ratón en las coordenadas del juego (1280x720), sea cual sea el tamaño de la ventana."""
    x, y = pygame.mouse.get_pos()
    return int((x - _view["ox"]) / _view["scale"]), int((y - _view["oy"]) / _view["scale"])


def set_view(scale: float, ox: float, oy: float) -> None:
    _view.update(scale=scale, ox=ox, oy=oy)


GOLD = (222, 196, 120)
CREAM = (246, 236, 208)


class Resources:
    def __init__(self) -> None:
        self._img: dict[tuple, pygame.Surface] = {}
        self._fonts: dict[tuple, pygame.font.Font] = {}
        self._snd: dict[str, list[pygame.mixer.Sound]] = {}
        self.sound_on = pygame.mixer.get_init() is not None
        self.music_on = True

    # ---- imágenes
    def image(self, rel: str, scale: float | tuple[int, int] | None = None) -> pygame.Surface:
        key = (rel, scale)
        if key not in self._img:
            base = self._img.get((rel, None))
            if base is None:
                base = pygame.image.load(str(ASSETS / rel)).convert_alpha()
                self._img[(rel, None)] = base
            if scale is None:
                self._img[key] = base
            else:
                size = scale if isinstance(scale, tuple) else (round(base.get_width() * scale), round(base.get_height() * scale))
                self._img[key] = pygame.transform.smoothscale(base, size)
        return self._img[key]

    def background(self, rel: str) -> pygame.Surface:
        key = (rel, "bg")
        if key not in self._img:
            self._img[key] = pygame.image.load(str(ASSETS / rel)).convert()
        return self._img[key]

    # ---- fuentes
    def font(self, kind: str, size: int) -> pygame.font.Font:
        files = {"sans": "NotoSans-Bold.ttf", "serif": "NotoSerif-Bold.ttf",
                 "mono": "DejaVuSansMono-Bold.ttf", "crawl": "LibreFranklin-Bold.ttf"}
        key = (kind, size)
        if key not in self._fonts:
            self._fonts[key] = pygame.font.Font(str(ASSETS / "fonts" / files[kind]), size)
        return self._fonts[key]

    def text(self, kind: str, size: int, text: str, color=CREAM, shadow: bool = False) -> pygame.Surface:
        surf = self.font(kind, size).render(text, True, color)
        if not shadow:
            return surf
        out = pygame.Surface((surf.get_width() + 2, surf.get_height() + 2), pygame.SRCALPHA)
        out.blit(self.font(kind, size).render(text, True, (0, 0, 0)), (2, 2))
        out.blit(surf, (0, 0))
        return out

    # ---- sonido
    def _variants(self, name: str) -> list[pygame.mixer.Sound]:
        """name = 'cards/deal' reúne deal.ogg y deal_1.ogg, deal_2.ogg, ..."""
        if name not in self._snd:
            folder, stem = name.split("/")
            files = sorted((ASSETS / "sounds" / folder).glob(f"{stem}.ogg")) + \
                sorted((ASSETS / "sounds" / folder).glob(f"{stem}_[0-9]*.ogg"))
            self._snd[name] = [pygame.mixer.Sound(str(f)) for f in files] if self.sound_on else []
        return self._snd[name]

    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.sound_on:
            return
        variants = self._variants(name)
        if variants:
            snd = random.choice(variants)
            snd.set_volume(volume)
            snd.play()

    def start_music(self) -> None:
        if not self.sound_on:
            return
        pygame.mixer.music.load(str(ASSETS / "sounds" / "music" / "menu_loop.ogg"))
        pygame.mixer.music.set_volume(0.3)
        pygame.mixer.music.play(-1)

    def toggle_music(self) -> None:
        self.music_on = not self.music_on
        if self.sound_on:
            pygame.mixer.music.set_volume(0.3 if self.music_on else 0.0)
