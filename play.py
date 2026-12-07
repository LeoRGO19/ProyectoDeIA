"""Demo interactiva del Blackjack de Gymnasium.

Uso:
    python play.py

Controles:
    H / flecha derecha -> pedir carta
    S / flecha abajo   -> plantarse
    R                  -> nueva mano
    ESC o cerrar       -> salir
"""

import time

import pygame

from third_party.gymnasium_blackjack import BlackjackEnv, is_bust, sum_hand


def main() -> None:
    env = BlackjackEnv(render_mode="human")
    pygame.display.set_caption(
        "Blackjack - H: pedir | S: plantarse | R: nueva mano | ESC: salir"
    )

    obs, _ = env.reset()
    done = False
    last_reward = 0.0
    started = time.time()

    print("Controles: H=pedir, S=plantarse, R=nueva mano, ESC=salir.")

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                env.close()
                return
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_ESCAPE:
                env.close()
                return
            if done:
                if event.key == pygame.K_r:
                    obs, _ = env.reset()
                    done = False
                    last_reward = 0.0
                continue
            if event.key in (pygame.K_h, pygame.K_RIGHT):
                obs, last_reward, terminated, truncated, _ = env.step(1)
                done = terminated or truncated
            elif event.key in (pygame.K_s, pygame.K_DOWN):
                obs, last_reward, terminated, truncated, _ = env.step(0)
                done = terminated or truncated
            if done:
                estado = "PASADO" if is_bust(env.player) else str(sum_hand(env.player))
                print(
                    f"Jugador: {estado} {env.player} | "
                    f"Crupier: {sum_hand(env.dealer)} {env.dealer} | "
                    f"reward={last_reward:+.1f} | pulsa R para otra mano"
                )

        # Cierre de seguridad tras 10 minutos.
        if time.time() - started > 600:
            env.close()
            return

        time.sleep(0.02)


if __name__ == "__main__":
    main()
