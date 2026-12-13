# Documentación

Una carpeta de documentación por cada carpeta de código. Cada documento explica los archivos, las funciones importantes y los bloques críticos, es decir, las partes donde un cambio pequeño rompe algo.

| Documento | Código que explica |
|---|---|
| [blackjack/](blackjack/README.md) | `blackjack/`: reglas, mesa, power-ups, observación y eventos |
| [agents/](agents/README.md) | `agents/`: Monte Carlo, planificador y agentes de referencia |
| [experiments/](experiments/README.md) | `experiments/`: entrenamiento, evaluación y análisis |
| [ui/](ui/README.md) | `play.py` y `ui/`: la interfaz en pygame |
| [presentacion/](presentacion/README.md) | Plan de la presentación de resultados: diapositivas, fuentes de datos y fragmentos de código |

## Cómo se conectan las piezas

```
            Observation + acciones legales
 Table  ───────────────────────────────────▶  Agent.act()
(blackjack)  ◀───────────────────────────────  (agents)
   │              Action elegida
   │  events / history
   ├──▶ ui/        anima los eventos y cuenta estadísticas
   └──▶ experiments/   juega miles de rondas y mide los resultados
```

- `Table` es la única que conoce el orden del zapato. Los agentes solo reciben una `Observation` y la lista de acciones legales.
- Un agente no sabe si lo usa la interfaz o un experimento: ambos llaman a `Table.step()` con lo que devuelve `act()`.
- Al terminar cada mano, la mesa entrega `Result.reward` a `Agent.end_round()`. Solo Monte Carlo aprende con ella.

## Constantes que más afectan al resto

Están en `blackjack/rules.py`.

| Constante | Valor | Quién depende de ella |
|---|---|---|
| `INITIAL_CHIPS` | 1000 | Mesa, tramos de capital de Monte Carlo, interfaz |
| `MIN_BET` | 100 | Mesa, apuestas, ruina (`after < MIN_BET`), pruebas |
| `COOLDOWN_HANDS` | 5 | Mesa, compra de power-ups |

Los modelos de Monte Carlo guardados en `experiments/artifacts/models/` se entrenaron con un `MIN_BET` concreto. Si cambias una de estas constantes hay que reentrenar (ver [experiments](experiments/README.md)).

## Pruebas (`tests/`)

Se ejecutan con `python -m pytest tests -q`.

| Archivo | Qué comprueba |
|---|---|
| `test_cards.py` | Valor del as y empates con naturales |
| `test_shoe.py` | Corte del zapato, conservación de cartas y que `peek()` no altera la partida |
| `test_table.py` | Crupier en 17 blando e información pública, natural del crupier, ruina, barajado entre rondas y equivalencia con el adaptador Gymnasium |
| `test_powerups.py` | X-Ray privado y all in, Swap tras pasarse, Shield, espera de 5 rondas completas y compras no permitidas |
| `test_block_a_edges.py` | Casos límite: power-ups sin usar, 21 tras Swap, pérdida impar con Shield y ruina simultánea en duelo |
| `test_contracts.py` | Precios, apuestas, recompensa finita tras perder un all in, agente aleatorio y registro de eventos |
| `test_block_b.py` | Abstracción de estados de Monte Carlo, actualización First-Visit, guardar/cargar, validación en `Blackjack-v1`, planificador contra estrategia básica y el flujo completo entrenar, evaluar y analizar en pequeño |
| `test_ui_smoke.py` | Interfaz sin ventana: menús, modo espectador, compra antes de apostar, compra bloqueada en espera, Swap, límite de manos con estadísticas y pantalla de límite |
| `simulate_block_a.py` | No es una prueba: simula 4 sesiones de 25.000 rondas con dos asientos y verifica los saldos |

`test_ui_smoke.py` usa `SDL_VIDEODRIVER=dummy` y `SDL_AUDIODRIVER=dummy`, por lo que corre sin pantalla ni sonido. Varias pruebas (`test_table.py`, `test_powerups.py`, `test_contracts.py` y `test_block_a_edges.py`) contienen importes calculados con `MIN_BET = 100`.
