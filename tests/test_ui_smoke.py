"""Prueba de humo de la interfaz: sin ventana ni sonido, la mesa debe correr sin errores."""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest

pygame = pytest.importorskip("pygame")

from ui.app import App
from ui.game import GameScene
from ui.menus import DeckScene, DealerScene, IntroScene, ModeScene


@pytest.fixture(scope="module")
def app():
    return App()


def run(app, scene, seconds, dt=1 / 30):
    app.scene = scene
    for _ in range(int(seconds / dt)):
        scene.update(dt)
    scene.draw(app.screen)


@pytest.mark.parametrize("scene_cls", [IntroScene, ModeScene, DeckScene, DealerScene])
def test_menus_draw(app, scene_cls):
    run(app, scene_cls(app), 1.0)


@pytest.mark.parametrize("mode", ["both", "monte_carlo", "planner"])
def test_spectator_plays_rounds(app, mode):
    app.settings.mode, app.settings.seed = mode, 3
    scene = GameScene(app)
    scene.speed_i = 4
    run(app, scene, 60)
    assert scene.round_no >= 3
    assert all(chips >= 0 for chips in scene.table.chips)


def test_human_buys_before_betting(app):
    from blackjack.rules import Action, Phase
    app.settings.mode, app.settings.seed = "you", 14
    scene = GameScene(app)
    scene.speed_i = 4

    def wait():
        for _ in range(900):
            scene.update(1 / 30)
            if scene.buttons:
                return

    wait()
    assert any(b.tag == Action.BUY_NONE for b in scene.buttons)          # primero se elige el power-up
    assert scene.table.phase == Phase.BET
    scene.press(next(b for b in scene.buttons if b.tag == Action.BUY_XRAY))
    wait()
    assert any(b.tag == Action.BET_MIN for b in scene.buttons)           # luego se apuesta
    scene.press(next(b for b in scene.buttons if b.tag == Action.BET_MIN))
    wait()
    assert scene.table.hands[0].power is not None                         # la compra llegó a la mesa
    assert not any(b.tag == Action.BUY_NONE for b in scene.buttons)


def test_human_is_not_asked_to_buy_during_cooldown(app):
    from blackjack.rules import Action, Phase, PowerUp
    app.settings.mode, app.settings.seed = "you", 14
    scene = GameScene(app)
    scene.speed_i = 4
    scene.table.cooldown[0] = 3          # simula una compra reciente
    for _ in range(600):
        scene.update(1 / 30)
        if scene.buttons:
            break
    scene.press(next(b for b in scene.buttons if b.tag == Action.BET_MIN))
    for _ in range(900):
        scene.update(1 / 30)
        assert not any(b.tag == Action.BUY_NONE for b in scene.buttons)
        if scene.table.phase == Phase.PLAY and scene.buttons:
            break
    assert scene.table.phase in (Phase.PLAY, None)
    assert scene.table.hands[0].power is None


def test_swap_discards_the_card_and_deals_a_new_one(app):
    from blackjack.rules import Action, Phase
    for seed in range(1, 12):
        app.settings.mode, app.settings.seed = "you", seed
        scene = GameScene(app)
        scene.speed_i = 4

        def wait_buttons():
            for _ in range(900):
                scene.update(1 / 30)
                if scene.buttons or scene.table.phase is None and not scene.busy and scene.round_no:
                    return

        wait_buttons()
        scene.press(next(b for b in scene.buttons if b.tag == Action.BUY_REPLACE))
        wait_buttons()
        scene.press(next(b for b in scene.buttons if b.tag == Action.BET_MIN))
        wait_buttons()
        use = next((b for b in scene.buttons if b.tag == Action.USE_REPLACE and b.enabled), None)
        if use is None:
            continue
        before = list(scene.seats[0].cards)
        scene.press(use)
        for _ in range(600):
            scene.update(1 / 30)
        after = scene.seats[0].cards
        assert len(after) == len(before)
        assert after[-1] is not before[-1] and after[:-1] == before[:-1]
        assert not scene.leaving
        return
    pytest.skip("ninguna semilla dejó usar el swap")
