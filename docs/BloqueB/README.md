# Bloque B · Agentes, Entrenamiento y Evaluación

Este bloque implementa los dos agentes principales del proyecto (**First-Visit Monte Carlo Control** y el **Planificador Expectimax MAX/CHANCE**) junto con la tubería reproducible de entrenamiento, evaluación estadística (30 réplicas × 10.000 rondas) y generación automática de tablas y figuras.

## Ejecutar y verificar

Desde la raíz del repositorio:

```sh
python -m pytest -q
python -m experiments.train
python -m experiments.evaluate
python -m experiments.analyze
```

Con un solo comando (`python -m experiments.analyze`), el sistema verifica si existen los modelos entrenados y las corridas de evaluación (y si faltan, los ejecuta automáticamente) y regenera todas las tablas en `experiments/artifacts/report/tables.md` y los gráficos en `experiments/artifacts/report/figures/`.

---

## Fase 4: Agente Monte Carlo (`agents/mc_control.py`)

`MCControlAgent` implementa **First-Visit Monte Carlo Control** con política $\epsilon$-greedy:

- **Abstracción de estados (`encode_state`)**:
  - **Conteo de cartas (`true_count_bin`)**: Conteo verdadero Hi-Lo discretizado en $\{-2, -1, 0, +1, +2\}$ a partir de `obs.seen` (cartas bajas $2..6$ suman $+1$, cartas altas $10$ y As restan $-1$, normalizado por los mazos restantes).
  - **Tramos de capital (`chips_tier`)**: 4 niveles según la razón `chips / INITIAL_CHIPS` ($<25\%$, $25\%..75\%$, $75\%..150\%$, $\ge 150\%$).
  - **Estados por fase**:
    - `("bet", tier, tc)` para elegir el nivel de apuesta.
    - `("buy", tier, tc, bet_idx)` para decidir si comprar un power-up.
    - `("play", total, soft, dealer_up)` en juego ordinario, y estados especializados `play_pu1` (incluye suma real de las dos cartas del crupier y grupo de la próxima carta), `play_pu2` (incluye grupo de la última carta recibida, permitiendo decidir incluso con total $>21$) y `play_pu3` (con escudo disponible).
- **Recompensa**: Actualiza con la recompensa logarítmica de Kelly (`log_reward(before, after)`), que incorpora el costo pagado por el power-up.
- **Validación en `Blackjack-v1`**: Incluye `act_gym_v1` y `train_on_gym_v1` para validar directamente contra el entorno estándar de Gymnasium, y `basic_strategy_agreement()` para medir la convergencia hacia la estrategia básica S17.
- **Persistencia**: `save(path)` y `MCControlAgent.load(path, freeze=True)` serializan la tabla $Q$, conteo de visitas y metadatos en JSON. Al evaluar se congela con $\epsilon = 0$.

---

## Fase 5: Agente Planificador (`agents/planner.py`)

`PlannerAgent` calcula la acción óptima en cada decisión mediante búsqueda en un **árbol MAX/CHANCE (expectimax)** sin requerir entrenamiento:

- **Modos de baraja**:
  - `replacement=True`: Usa las probabilidades exactas de baraja infinita (`INFINITE_PROBS`) y reproduce el **100 % (170/170)** de los estados de la estrategia básica S17.
  - `replacement=False`: Calcula las probabilidades a partir de las cartas no vistas de los 6 mazos (`FULL_SHOE_COUNTS - obs.seen`), condicionando la distribución del crupier al hecho de que ya revisó y descartó blackjack natural antes de abrir la fase `PLAY`.
- **Caché y latencia**: Utiliza `@lru_cache` sobre la distribución final del crupier y los subárboles expectimax, además de medir el tiempo de cada llamada a `act()` en `last_decision_seconds` y `decision_times` (~14–50 µs por decisión).
- **Valoración de power-ups**:
  - **PU1 (Rayos X)**: Condiciona el árbol en la carta oculta real (`hole_card`) y evalúa `HIT` sabiendo exactamente cuál es `next_card`.
  - **PU2 (Reemplazo)**: Evalúa `USE_REPLACE` integrando sobre las cartas no vistas al sustituir `hand[-1]` (incluso cuando la mano actual supera 21), y al evaluar `HIT` considera la opción futura de reemplazar la carta robada.
  - **PU3 (Escudo)**: Evalúa `USE_SHIELD` reduciendo el multiplicador de pérdida a la mitad (`loss(stake, True) / stake`).
- **Apuesta y compra con criterio de Kelly**: En las fases `BET` y `BUY` maximiza la esperanza de `log_reward(chips, chips_after)` sopesando probabilidad de victoria, empate, pérdida y el precio del power-up.

---

## Fase 7: Entrenamiento, Evaluación y Análisis (`experiments/`)

- `experiments/train.py`: Entrena 300.000 manos por variante (`base`, `pu1`, `pu2`, `pu3`, `all`), guardando checkpoints intermedios (`10k`, `25k`, `50k`, `100k`, `150k`, `200k`, `250k`, `300k`), el modelo final y la curva de aprendizaje.
- `experiments/evaluate.py`:
  - **7.1 Control**: Compara `MCControlAgent`, `PlannerAgent` y `BasicAgent` con reemplazo (`InfiniteShoe`) y la misma observación.
  - **7.2 Piloto**: Mide velocidad de simulación y verifica precios (8 %, 5 %, 7 %) y espera de 5 manos.
  - **7.4 y 7.5 Evaluación**: Con políticas congeladas ($\epsilon = 0$) y semillas nuevas (`50000+`), evalúa 30 réplicas de 10.000 rondas por variante en **mesas separadas** (1 asiento) y en **mesa compartida** (2 asientos, tanto en horizonte fijo como en duelo de supervivencia).
- `experiments/analyze.py`: Calcula medias e intervalos de confianza del 95 % entre las 30 réplicas y genera:
  - `experiments/artifacts/report/tables.md` y `summary_metrics.json`
  - `experiments/artifacts/report/figures/learning_curves.png`
  - `experiments/artifacts/report/figures/returns_by_variant.png`
  - `experiments/artifacts/report/figures/bet_distribution.png`
  - `experiments/artifacts/report/figures/shared_table_duel.png`
