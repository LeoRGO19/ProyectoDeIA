# `agents/`: los jugadores

Todos los agentes implementan la misma interfaz y solo ven una `Observation` y la lista de acciones legales. Ninguno puede ver el zapato.

| Archivo | Agente | Aprende |
|---|---|---|
| `base.py` | Interfaz `Agent` | |
| `basic.py` | `BasicAgent`: estrategia básica, siempre apuesta el mínimo | No |
| `random_agent.py` | `RandomAgent`: acción legal al azar, para pruebas | No |
| `mc_control.py` | `MCControlAgent`: Monte Carlo Control | Sí |
| `planner.py` | `PlannerAgent`: planificador expectimax y Kelly | No |

`agents/__init__.py` exporta las cinco clases.

## `base.py`: la interfaz

```python
class Agent(ABC):
    def act(self, observation, legal_actions) -> Action: ...   # obligatorio
    def end_round(self, reward: float) -> None: ...            # opcional
```

`act()` se llama en las tres fases (apostar, comprar y jugar) y debe devolver una de las acciones de `legal_actions`: la mesa rechaza lo demás con `ValueError`. `end_round()` recibe el `reward` de Kelly de la mano terminada; solo Monte Carlo lo usa.

## `basic.py` y `random_agent.py`

`BasicAgent` apuesta `BET_MIN`, no compra nada y aplica la estrategia básica S17 restringida a pedir y plantarse:

- Mano blanda: se planta con 19 o más, o con 18 frente a 2–8.
- Mano dura: se planta con 17 o más, con 13–16 frente a 2–6, o con 12 frente a 4–6.
- En cualquier otro caso pide.

Esta tabla está duplicada en `MCControlAgent._default_action` y en `basic_strategy_agreement()`, que mide cuánto se parece Monte Carlo a la estrategia básica. Si la cambias, cámbiala en los tres sitios.

`RandomAgent(seed)` elige con un `Random` propio entre las acciones legales.

## `mc_control.py`: Monte Carlo Control

Aprende por ensayo y error con **First-Visit Monte Carlo** y política ε-greedy. Guarda un valor Q por cada par (estado, acción) y, al terminar cada mano, lo acerca a la recompensa obtenida.

### Abstracción de estados

El número de estados posibles es enorme, así que `encode_state(obs)` reduce la observación a una tupla pequeña:

| Fase | Estado | Qué contiene |
|---|---|---|
| Apuesta | `("bet", tramo, tc)` | Tramo de capital y conteo de cartas |
| Compra | `("buy", tramo, tc, nivel_de_apuesta)` | Lo anterior más la apuesta ya elegida |
| Juego normal | `("play", total, blando, crupier)` | Suma (máx. 22), si hay as blando y carta visible del crupier |
| Con X-Ray | `("play_pu1", total, blando, crupier2, grupo_siguiente)` | Usa la suma real de las dos cartas del crupier y el grupo de la próxima carta |
| Con Swap sin usar | `("play_pu2", total, blando, crupier, grupo_última)` | Incluye el grupo de la última carta recibida, para decidir cuándo cambiarla |
| Con Shield sin usar | `("play_pu3", total, blando, crupier)` | |

- `chips_tier(chips)`: tramo del capital respecto a `INITIAL_CHIPS`: 0 si es menos del 25 %, 1 de 25 a 75 %, 2 de 75 a 150 % y 3 de 150 % en adelante.
- `true_count_bin(seen)`: conteo verdadero Hi-Lo (bajas 2–6 suman, as y dieces restan) dividido por los mazos que quedan, y discretizado en −2..+2. Con zapato infinito (`replacement=True`) siempre es 0.
- `card_group(card)`: 0 desconocida, 1 as, 2 baja (2–6), 3 media (7–9), 4 diez.

### Aprendizaje

- `act(obs, legal)`: calcula el estado y elige. Si está entrenando, con probabilidad `epsilon` explora al azar, y si no explota `_best_action`. Guarda cada `(estado, acción)` en `self.episode`. Al explorar en la fase de apuesta, el 90 % de las veces evita 50 % y all in.
- `end_round(reward)`: **el bloque más importante del archivo.** Recorre `self.episode`, ignora los pares repetidos (first-visit) y actualiza `Q ← Q + (G − Q) / n`, donde `n` es el número de visitas al par y `G` es la recompensa de la mano. Con `gamma = 1`, todas las decisiones de la mano reciben la misma recompensa: apostar, comprar y jugar se premian o castigan juntos. Después reduce `epsilon` (`epsilon_decay`) hasta `epsilon_min`.
- `_best_action(state, legal)`: elige la acción de mayor Q. Si el estado nunca se visitó, o hay empate, usa `_default_action` (apuesta mínima, no comprar, y estrategia básica al jugar). Esto hace que Monte Carlo se comporte de forma razonable en estados poco vistos.
- `freeze()`: pone `epsilon = 0` y desactiva el aprendizaje. Se usa para evaluar y para la interfaz.
- `basic_strategy_agreement()`: compara la política con la estrategia básica en 170 estados (12–20 duro y 13–20 blando, crupier 1–10). Es la métrica de convergencia del entrenamiento.

### Guardar y cargar

`save(path)` escribe un JSON con la tabla Q, las visitas, los hiperparámetros y `replacement`. `MCControlAgent.load(path, freeze=True)` lo recupera. Los estados (tuplas) se guardan como listas. Los modelos entrenados están en `experiments/artifacts/models/<variante>/`.

### Validación con Gymnasium

`act_gym_v1()` y `train_on_gym_v1()` entrenan el mismo agente en el `Blackjack-v1` estándar de Gymnasium. Sirven para comprobar que la implementación converge hacia la estrategia básica en un entorno conocido.

### Puntos a tener en cuenta

- La tabla Q se aprende con el `MIN_BET` y el `INITIAL_CHIPS` del entrenamiento: el tramo de capital y los importes dependen de ellos. Si cambian, hay que reentrenar.
- Compra poco y casi solo con el capital bajo. En el modelo `all` entrenado con `MIN_BET = 100`, Shield tiene mejor valor Q que no comprar en los estados de capital crítico (tramo 0) bien visitados; por ejemplo, en `("buy", 0, 0, 2)`, −0,12 con 1539 visitas frente a −0,40 con 2961. En la evaluación compra en el 1,5 % de las manos (casi todo Shield). Si cambia `MIN_BET`, hay que repetir este análisis.
- En ese mismo modelo, 11 de los 20 estados de apuesta eligen el mínimo; en la evaluación apuesta más del mínimo en el 12 % de las manos.

## `planner.py`: planificador

No aprende. En cada decisión calcula el valor esperado exacto de cada acción con un árbol **MAX/CHANCE** (expectimax): el jugador elige la mejor acción (MAX) y las cartas futuras se promedian por su probabilidad (CHANCE). Funciona con `PlannerAgent(replacement=False)` (6 mazos reales) o `replacement=True` (zapato infinito).

### Probabilidades

- `unseen_probs(seen, replacement)`: probabilidad de la próxima carta para cada valor 1..10. Con `replacement=True`, o sin cartas vistas, usa `INFINITE_PROBS` (24 cartas de cada valor 1–9 y 96 de valor 10 sobre 312). Si no, resta lo visto del zapato completo y **cuantiza** a pasos del 1 % por clase (as, bajas, medias, dieces) para que las claves de caché se repitan.
- `dealer_distribution(up, hole, probs)`: probabilidad de que el crupier termine en 17, 18, 19, 20, 21 o se pase. **Está condicionada a que el crupier no tenga natural**, porque la mesa ya lo comprobó antes de abrir la fase de juego. Con X-Ray, `hole` es conocida y se usa tal cual. `_dealer_finish_dist` es la recursión que simula el juego del crupier.
- `stand_outcome_probs(total, natural, dealer_dist)`: probabilidad de ganar, empatar o perder al plantarse con un total.

### El árbol

- `_expectimax_play(total, blando, natural, dealer_dist, probs, shield_disponible, shield_activo, mult_pérdida)`: devuelve `(valor_esperado_por_ficha_apostada, mejor_acción)`. Compara plantarse, pedir carta (promediando sobre cada carta posible) y activar el escudo. Está decorada con `@lru_cache`, que es lo que hace que cada decisión tarde decenas de microsegundos.
- `evaluate_play_actions(obs, legal)`: versión completa para manos con X-Ray, Swap o Shield. Con X-Ray condiciona al crupier conocido y a la próxima carta. Con Swap integra sobre las cartas no vistas al sustituir la última, incluso con más de 21. Con Shield reduce la pérdida a la mitad.
- `act(obs, legal)`: en las fases de apuesta y compra llama a `_choose_bet` y `_choose_buy`. En juego, usa un camino rápido con caché si no hay power-up relevante y `evaluate_play_actions` en los demás casos. Mide el tiempo de cada llamada en `decision_times`.

### Apuesta y compra (criterio de Kelly)

- `_kelly_expected_utility(chips, stake, paid, p_win, p_push, p_loss, shield)`: esperanza de `log_reward` para una apuesta, con su precio y su probabilidad de ganar, empatar y perder.
- `_choose_bet`: de las cinco apuestas, elige la de mayor utilidad.
- `_choose_buy`: calcula la utilidad de no comprar y de cada power-up, y compra solo si alguno la supera.
- `_base_round_distribution` y `_quick_round_distribution`: estiman la probabilidad de ganar, empatar y perder una mano antes de repartir. **Son aproximaciones**: `p_push = 0.085` es una constante, y `_quick_round_distribution` corrige por la composición del zapato con un factor empírico (0,55).

### Puntos a tener en cuenta

- En `_choose_buy`, la ventaja de X-Ray (+0,115) y Swap (+0,095) son constantes aproximadas, y Shield se calcula con la fórmula de pérdida. Con `MIN_BET = 100` nunca compra X-Ray ni Swap, porque su precio (8 y 5 % de las fichas) supera esa ventaja. Sí compra Shield en el 1,8 % de las manos, y eso reduce a la mitad su pérdida logarítmica (de −33 a −17 ×10⁻³ por mano en la variante `pu3`). Las constantes de X-Ray y Swap no salen del propio árbol.
- Con `replacement=True` reproduce el 100 % de la estrategia básica S17 en los 170 estados de prueba.
- Las cachés `lru_cache` son globales al proceso: no se vacían entre agentes ni entre partidas. `PlannerAgent.cache_info()` informa de su tamaño.
