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


def test_round_limit_ends_the_game_with_stats(app):
    from ui.menus import EndScene
    app.settings.mode, app.settings.seed, app.settings.rounds = "both", 3, 10
    scene = GameScene(app)
    scene.speed_i = 4
    app.scene, app.pending, app.fading_out = scene, None, False
    for _ in range(3000):
        scene.update(1 / 30)
        if app.pending is not None:
            break
    app.settings.rounds = None
    assert isinstance(app.pending, EndScene)
    assert scene.table.round == 10
    assert app.pending.limit_hit and len(app.pending.players) == 2
    for p in app.pending.players:                          # las estadísticas cuadran con las manos jugadas
        assert p["played"] == 10 == p["won"] + p["lost"] + p["push"]
        assert sum(p["bets"].values()) == 10
        assert p["bought"] == sum(p["pu"].values())
    app.pending.update(1)
    app.pending.draw(app.screen)
    app.pending, app.fading_out = None, False


def test_limit_screen_draws(app):
    from ui.menus import LimitScene
    run(app, LimitScene(app), 0.5)


def test_limit_is_typed_with_the_keyboard(app):
    from ui.menus import LimitScene
    from ui.game import GameScene
    app.settings.rounds = None
    scene = LimitScene(app)
    app.scene, app.pending, app.fading_out = scene, None, False

    def key(k, ch=""):
        scene.handle(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=ch, mod=0))

    for ch in "1a2x0":
        key(ord(ch), ch)
    assert scene.text == "120"                 # solo dígitos
    key(pygame.K_BACKSPACE)
    assert scene.text == "12"
    key(pygame.K_RETURN)
    assert app.settings.rounds == 12 and isinstance(app.pending, GameScene)
    # vacío = sin límite; 0 se rechaza
    app.pending, app.fading_out = None, False
    scene = LimitScene(app)
    key(ord("0"), "0")
    key(pygame.K_RETURN)
    assert app.pending is None
    scene.text = ""
    key(pygame.K_RETURN)
    assert app.settings.rounds is None and isinstance(app.pending, GameScene)
    app.pending, app.fading_out = None, False
