# ProyectoDeIA

Comparativa en Blackjack: **Monte Carlo Control** frente a un **planificador de valor esperado**.

> Estado: fase 0, [bloque A (juego, fichas y power-ups)](docs/BloqueA/README.md) y [bloque B (agentes, entrenamiento y evaluación)](docs/BloqueB/README.md) completos. El plan está en [`PLAN.md`](PLAN.md).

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
| `experiments/` | `train.py`, `evaluate.py`, `analyze.py` y `configs/` |
| `tests/` | Pruebas |
| `third_party/` | Blackjack de Gymnasium (licencia MIT), solo como referencia |

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Orden de desarrollo

1. Cartas y zapato, con pruebas.
2. Mesa base e interfaz de agentes.
3. Estrategia básica, Monte Carlo y planificador.
4. Power-ups.
5. Experimentos y análisis.

## Créditos y licencia

El entorno parte del Blackjack de [Gymnasium](https://github.com/Farama-Foundation/Gymnasium) (Farama Foundation), versión 1.4.0.

- [Documentación de Blackjack-v1](https://gymnasium.farama.org/environments/toy_text/blackjack/)
- [Código original](https://github.com/Farama-Foundation/Gymnasium/blob/v1.4.0/gymnasium/envs/toy_text/blackjack.py), copiado en `third_party/gymnasium_blackjack.py`
- Licencia MIT: [`third_party/LICENSE`](third_party/LICENSE)
