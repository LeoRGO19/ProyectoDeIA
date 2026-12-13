# `experiments/`: entrenar, evaluar y analizar

Tres pasos que se ejecutan en orden y se comunican por archivos en `experiments/artifacts/`:

```
train.py  ──▶  artifacts/models/<variante>/        modelos y registros de entrenamiento
                     │
evaluate.py ◀────────┘
    └──▶  artifacts/evaluation_results.json         resultados de las réplicas
                     │
analyze.py ◀─────────┘
    └──▶  artifacts/report/                         tablas y figuras
```

```bash
python -m experiments.train
python -m experiments.evaluate
python -m experiments.analyze
```

Cada paso crea lo que le falta del anterior: `evaluate` entrena las variantes que no tengan modelo y `analyze` lanza la evaluación si no existe `evaluation_results.json`. Por eso `python -m experiments.analyze` sirve por sí solo, aunque tarda mucho la primera vez.

## Variantes

Cada variante es un conjunto de power-ups disponibles en la mesa. Se define en `train.py` (`VARIANTS`) y se reutiliza en la evaluación.

| Variante | Power-ups |
|---|---|
| `base` | Ninguno |
| `pu1` | X-Ray |
| `pu2` | Swap |
| `pu3` | Shield |
| `all` | Los tres |

## `train.py`

Entrena un `MCControlAgent` por variante jugando contra el crupier en una mesa de un asiento (`mode="fixed"`, tantas rondas como manos de entrenamiento).

**Opciones:** `--hands` (por defecto 300.000), `--seed` (2026), `--variants` (por defecto las cinco), `--out-dir` y `--planner-reference` (solo genera la curva del planificador, sin entrenar Monte Carlo).

**Funciones**
- `train_variant(variant, hands, seed, replacement, checkpoints, out_dir)`: entrena una variante y devuelve su resumen.
- `train_all(hands, seed, variants, out_dir)`: entrena varias. Cada variante usa la semilla `seed + 100 · posición`.
- `planner_reference_variant(variant, hands, seed, window, out_dir)`: el planificador juega las mismas manos de entrenamiento, con la misma semilla, y registra cada 5.000 manos el log-reward medio, las fichas medias, el tiempo medio por decisión y el tamaño de la caché. No aprende: sirve de referencia para la curva de Monte Carlo. Las cartas coinciden mientras las decisiones coinciden; después cada agente sigue su propia partida.
- `planner_reference_all(...)`: lo mismo para varias variantes, con las semillas de `train_all`. Se ejecuta siempre al final de `python -m experiments.train`.

**Bloques críticos**
1. *Decaimiento de ε.* `decay = (0.01 / 0.35) ** (1 / hands)` hace que la exploración baje de 0,35 a 0,01 justo al terminar, sea cual sea el número de manos. Con pocas manos se explora más rápido.
2. *Bucle principal.* `table.play_round([agent])` juega una mano completa y llama a `agent.end_round()`, que es donde ocurre el aprendizaje.
3. *Curva de aprendizaje.* Cada 5.000 manos (y en cada checkpoint) se guarda la media de `log_reward` y de fichas ganadas de esa ventana, el acuerdo con la estrategia básica, los estados aprendidos y ε.

**Salida** en `artifacts/models/<variante>/`:
- `mc_<variante>_<manos>.json`: checkpoints a 10k, 25k, 50k, 100k, 150k, 200k, 250k y 300k manos.
- `mc_<variante>_final.json`: el modelo final. Es el que carga la interfaz (`all`) y la evaluación.
- `training_log_<variante>.json`: manos, semilla, tiempo, estados finales, acuerdo con la básica y `learning_curve`.
- `training_log_planner.json`: la curva de referencia del planificador para esa variante. El tamaño de la caché es acumulado, porque las cachés son globales al proceso.

## `evaluate.py`

Mide a los agentes ya entrenados. Las semillas de evaluación empiezan en `EVAL_BASE_SEED = 50_000`, separadas de las de entrenamiento (2026 y siguientes) para no evaluar con partidas ya vistas. Cada réplica es una partida distinta.

**Opciones:** `--replicas` (30), `--rounds` (10.000), `--train-hands` (300.000, solo si hay que entrenar algo), `--model-dir` y `--out`.

**Fases**

| Función | Fase | Qué hace |
|---|---|---|
| `run_pilot` | 7.2 | Mide el tiempo de cómputo y comprueba precios (8, 5 y 7 %) y la espera de 5 manos |
| `run_control_replacement` | 7.1 | Control: Monte Carlo base, planificador y estrategia básica con zapato infinito, sin power-ups |
| `evaluate_separate_tables` | 7.5a | Cada agente en su propia mesa, por variante: 30 réplicas de 10.000 rondas |
| `evaluate_shared_table` | 7.5b | Monte Carlo y planificador en la misma mesa, en `fixed` y en `survival` (duelo) |
| `run_full_evaluation` | 7.6 | Ejecuta todo, guarda el JSON y genera el informe |

**Funciones auxiliares**
- `load_or_train_mc_models`: carga los cinco modelos finales **congelados** (ε = 0). Si falta alguno, lo entrena.
- `_summarize_seat_history(table, seat)`: convierte el historial de una partida en las métricas del informe: recompensa media, fichas ganadas por ronda, retorno por ficha apostada, rondas hasta la primera ruina, distribución de apuestas y de compras, y power-ups usados.
- `estimate_agent_memory_bytes(agent)`: tamaño aproximado de las estructuras del agente.

**Bloque crítico: clasificación de las apuestas.** `_summarize_seat_history` no ve el nivel de apuesta, solo `Result.bet`, así que lo deduce: una apuesta igual a `MIN_BET` cuenta como mínima, una que usa todo lo disponible como all in, y el resto por su proporción sobre las fichas (hasta 15 % cuenta como 10 %, hasta 35 % como 25 % y el resto como 50 %). Consecuencia: con 1000 fichas, un 10 % y la apuesta mínima valen lo mismo (100) y quedan contados como mínimos. Si cambias `MIN_BET`, esta función se adapta sola.

## `analyze.py`

Lee `evaluation_results.json` y los registros de entrenamiento y escribe el informe.

- `mean_and_ci95(values)`: media e intervalo de confianza del 95 % entre las 30 réplicas.
- `_aggregate_replicas`: resume una lista de réplicas con media e IC por métrica.
- `_plot_*`: una función por figura.
- `analyze_results(results_path, model_dir, out_dir)`: ejecuta todo.

**Salida** en `artifacts/report/`:
- `tables.md`: todas las tablas.
- `summary_metrics.json`: los mismos números en JSON.
- `figures/learning_curves.png`: curvas de aprendizaje de Monte Carlo.
- `figures/training_comparison.png`: log-reward durante el entrenamiento, Monte Carlo frente al planificador, por variante.
- `figures/returns_by_variant.png`: retorno por variante y agente.
- `figures/bet_distribution.png`: distribución de niveles de apuesta.
- `figures/shared_table_duel.png`: duelo en mesa compartida.

## Cuándo hay que repetirlo todo

Si cambias `MIN_BET`, `INITIAL_CHIPS`, precios o reglas de la mesa, los modelos guardados dejan de corresponder a las reglas. Ejecuta los tres comandos de arriba en orden.

Cuidado con mezclar épocas: `learning_curves.png` se genera a partir de los `training_log_*.json` actuales, mientras que las tablas salen de `evaluation_results.json`. Si reentrenas y no reevalúas, el informe queda con datos de dos reglas distintas.

Las pruebas (`tests/test_block_b.py`) ejecutan el flujo completo en pequeño y escriben el informe en una carpeta temporal para no pisar el real.
