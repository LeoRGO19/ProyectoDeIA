# ProyectoDeIA

Blackjack con dos agentes que compiten contra el crupier: **Monte Carlo Control** (aprende jugando) y un **planificador** (calcula probabilidades). Se puede jugar tú, ver a un agente, o ver a los dos en la misma mesa. Incluye power-ups que se compran con fichas: X-Ray, Swap y Shield.

Documentación por carpeta (reglas, agentes, experimentos e interfaz): [`docs/`](docs/README.md).

## Instalación

Necesitas Python 3.10 o superior.

```bash
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Jugar (interfaz gráfica)

```bash
python play.py
```

Pasa por la intro, el modo de juego, la baraja, el crupier y el límite de manos, y llega a la mesa.

| Opción | Efecto |
|---|---|
| `--skip` | Salta la intro |
| `--seed 7` | Fija el orden de las cartas; la misma semilla repite la misma partida |
| `--rounds 200` | Límite de manos, sin preguntarlo en pantalla |

**Controles:** el ratón funciona en todas las pantallas. En la mesa, `H` pide carta y `S` se planta. `Espacio` pausa el modo espectador, `M` silencia la música, `F11` pasa a pantalla completa, `Esc` vuelve atrás. En la intro, `Enter` la salta.

Las partidas con agentes usan el modelo `experiments/artifacts/models/all/mc_all_final.json`. Al terminar, la pantalla final muestra las estadísticas de cada jugador: resultados, apuestas y power-ups.

## Entrenar y evaluar los agentes

Todo se ejecuta desde la carpeta del proyecto.

```bash
python -m experiments.train                # entrena Monte Carlo (5 variantes, 300.000 manos cada una)
python -m experiments.train --hands 50000 --variants all     # prueba rápida de una sola variante
python -m experiments.evaluate             # evalúa: 30 réplicas de 10.000 rondas
python -m experiments.analyze              # genera tablas y gráficos del informe
```

- Los modelos y el registro de cada entrenamiento (`training_log_<variante>.json`) quedan en `experiments/artifacts/models/<variante>/`.
- Los resultados de la evaluación quedan en `experiments/artifacts/evaluation_results.json`.
- El informe (tablas y figuras) queda en `experiments/artifacts/report/`.

El planificador no se entrena: calcula sus decisiones al momento. `python -m experiments.train --planner-reference` lo hace jugar las mismas manos de entrenamiento, como curva de referencia.

## Presentación

La presentación de resultados está en `presentacion/` (LaTeX Beamer): `presentacion.tex` y `presentacion.pdf`. Ver [`docs/presentacion/`](docs/presentacion/README.md) para regenerar los datos y compilarla.

## Pruebas

```bash
python -m pytest tests -q
```

## Cambiar las reglas

Las constantes están en `blackjack/rules.py`: fichas iniciales (`INITIAL_CHIPS`) y apuesta mínima (`MIN_BET`). Si las cambias, hay que **reentrenar** Monte Carlo y repetir la evaluación, y puede que algunas pruebas tengan que actualizar sus importes. El planificador se adapta solo.

## Estructura de carpetas

```
ProyectoDeIA/
├── play.py
├── requirements.txt
├── blackjack/               El juego, sin interfaz
│   ├── rules.py             Constantes, acciones, precios y apuestas
│   ├── table.py             Rondas, turnos, pagos y registro de eventos
│   ├── cards.py             Valor de las manos
│   ├── shoe.py              Zapato de 6 mazos
│   ├── powerups.py          X-Ray, Swap y Shield
│   ├── observation.py       Lo que ve cada agente
│   ├── events.py            Registro de lo que pasa en la ronda
│   └── gym_env.py           Adaptador a Gymnasium
├── agents/                  Los jugadores
│   ├── mc_control.py        Monte Carlo Control
│   ├── planner.py           Planificador
│   ├── basic.py             Estrategia básica de referencia
│   ├── random_agent.py      Agente aleatorio, para pruebas
│   └── base.py              Interfaz común
├── experiments/             Entrenamiento, evaluación y análisis
│   ├── train.py  evaluate.py  analyze.py
│   └── artifacts/           Modelos, resultados e informe generados
├── presentacion/            Presentación de resultados (LaTeX Beamer)
├── ui/
├── assets/
├── tests/
└── docs/                    Un documento por carpeta de código
```

## Créditos

- El entorno parte del Blackjack de [Gymnasium](https://github.com/Farama-Foundation/Gymnasium) (Farama Foundation, licencia MIT), versión 1.4.0.
- Sonidos y música: ver `assets/sounds/CREDITS.txt`. Fotos de los crupieres: ver `assets/dealers/CREDITS.txt`. Fuentes: licencias en `assets/fonts/licenses/`.
- Las imágenes de personajes de videojuegos (avatares y parte del arte de las barajas) son solo para uso académico, no para redistribuir.
