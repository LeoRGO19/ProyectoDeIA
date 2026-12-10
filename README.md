# ProyectoDeIA

Comparativa en Blackjack: **Monte Carlo Control** frente a un **planificador de valor esperado**.

> Estado: fase 0, [bloque A (juego, fichas y power-ups)](docs/BloqueA/README.md) y [bloque B (agentes, entrenamiento y evaluación)](docs/BloqueB/README.md) completos.

## Estructura

| Ruta | Contenido |
|---|---|
| `blackjack/` | Simulador |
| ├ `rules.py` | Constantes, acciones, precios y apuestas |
| ├ `events.py` | Registro de eventos de la ronda |
| ├ `cards.py` | Valores y evaluación de manos |
| ├ `shoe.py` | Zapato de 6 mazos y baraja con reemplazo |
| ├ `table.py` | Rondas, turnos, pagos y capital |
| ├ `powerups.py` | Rayos X, Reemplazo y Escudo |
| ├ `observation.py` | Información visible para los agentes |
| └ `gym_env.py` | Adaptador a Gymnasium |
| `agents/` | Agentes |
| ├ `base.py` | Interfaz común |
| ├ `random_agent.py` | Agente aleatorio para pruebas |
| ├ `basic.py` | Estrategia básica de referencia |
| ├ `mc_control.py` | Monte Carlo Control |
| └ `planner.py` | Planificador MAX/CHANCE |
| `ui/` | Interfaz en pygame (menús, mesa, animaciones, modo espectador) |
| `play.py` | Punto de entrada de la interfaz |
| `assets/` | Cartas, mesa, fichas, botones, pantallas, sonidos y fuentes |
| `experiments/` | `train.py`, `evaluate.py`, `analyze.py` y `configs/` |
| `tests/` | Pruebas |

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Jugar

```bash
python play.py            # intro, modo, baraja y crupier
python play.py --skip     # sin intro
python play.py --seed 7   # repite la misma partida
```

Modos: tú contra el crupier, Monte Carlo, planificador, o los dos agentes en la misma mesa. En la mesa, `H` pide carta,
`S` se planta, `Espacio` pausa el modo espectador, `M` silencia la música, `F11` alterna pantalla completa y `Esc` vuelve al menú.
Las partidas con agentes usan el modelo `experiments/artifacts/models/all/mc_all_final.json`.

## Orden de desarrollo

1. Cartas y zapato, con pruebas.
2. Mesa base e interfaz de agentes.
3. Estrategia básica, Monte Carlo y planificador.
4. Power-ups.
5. Experimentos y análisis.

## Créditos y licencia

El entorno parte del Blackjack de [Gymnasium](https://github.com/Farama-Foundation/Gymnasium) (Farama Foundation), versión 1.4.0.

- [Documentación de Blackjack-v1](https://gymnasium.farama.org/environments/toy_text/blackjack/)
