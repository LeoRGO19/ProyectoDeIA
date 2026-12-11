"""Blackjack: The AI is taking my job. Punto de entrada de la interfaz gráfica.

    python play.py            intro y menús
    python play.py --skip     salta la intro
    python play.py --seed 7   fija la semilla del zapato (la misma partida se puede repetir)
    python play.py --rounds 200   límite de manos (se elige también en la pantalla «Set a limit»)

Controles: ratón en todas las ventanas. En la mesa, H pide carta y S se planta; en el modo espectador,
ESPACIO pausa. M silencia la música, F11 alterna pantalla completa y ESC vuelve al menú.
"""
import argparse

from ui.app import App
from ui.menus import IntroScene, ModeScene


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip", action="store_true", help="salta la intro")
    parser.add_argument("--seed", type=int, default=None, help="semilla del zapato")
    parser.add_argument("--rounds", type=int, default=None, help="límite de manos")
    args = parser.parse_args()
    app = App()
    app.settings.seed = args.seed
    if args.rounds:
        app.settings.rounds, app.settings.rounds_preset = args.rounds, True
    app.run(ModeScene(app) if args.skip else IntroScene(app))


if __name__ == "__main__":
    main()
