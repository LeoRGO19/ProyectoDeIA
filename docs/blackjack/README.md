# `blackjack/`: el juego

Simulador sin interfaz. Hace todo lo que ocurre en la mesa: reparte, valida acciones, paga y lleva las fichas. No importa nada de `agents/`, `ui/` ni `experiments/`.

## Reglas en una página

- Uno o dos jugadores contra un crupier común. Cada uno empieza con `INITIAL_CHIPS` (1000).
- Cada ronda tiene tres fases: **apostar**, **comprar** (opcional) y **jugar**.
- La apuesta es uno de cinco niveles: mínimo (`MIN_BET`, 100), 10 %, 25 %, 50 % o todo (all in). Los porcentajes son sobre las fichas al abrir la ronda y nunca bajan del mínimo.
- El crupier se planta en 17 (también el 17 blando) y comprueba su natural antes de los turnos.
- El natural paga 1:1, gana a cualquier otro 21 y empata con otro natural.
- Un jugador queda arruinado cuando termina la mano con menos de `MIN_BET` fichas.
- El primer asiento rota en cada ronda (`round % players`).

### Power-ups

Se compra uno como máximo por mano y caduca al pagar. El precio se calcula sobre las fichas antes de apostar y se cobra siempre, también si se empata o pierde.

| ID | Nombre | Precio | Efecto |
|---|---|---|---|
| `pu1` | X-Ray | 8 % | Su dueño ve la carta oculta del crupier y la próxima carta del zapato durante toda su mano |
| `pu2` | Swap | 5 % | Cambia la última carta de la mano por una nueva, incluso después de pasarse de 21 |
| `pu3` | Shield | 7 % | Se activa durante el turno. Si la mano pierde, solo se paga la mitad de la apuesta (redondeada hacia arriba) |

Tras comprar hay que esperar `COOLDOWN_HANDS` (5) manos completas: la sexta vuelve a permitir comprar. La espera es independiente por asiento.

### Recompensa

`log_reward(antes, después) = ln(max(después, 1) / antes)`: el criterio de Kelly. El piso de 1 ficha evita `log(0)` al perderlo todo. Incluye el precio del power-up.

## Archivos

| Archivo | Qué hace |
|---|---|
| `rules.py` | Constantes, enumeraciones y fórmulas de dinero |
| `cards.py` | Evalúa manos |
| `shoe.py` | Zapatos reproducibles |
| `powerups.py` | Compra y efecto de los power-ups |
| `observation.py` | Lo que un agente puede ver |
| `events.py` | Registro de lo que pasa en una ronda |
| `table.py` | El motor: rondas, turnos, pagos |
| `gym_env.py` | Adaptador a Gymnasium para un asiento |

### `rules.py`

- `Phase` (`BET`, `BUY`, `PLAY`), `PowerUp` (`pu1`, `pu2`, `pu3`) y `Action` (apuestas, compras y acciones de juego). Los valores de texto son los que se guardan en los modelos y en los eventos, así que **no se deben renombrar**.
- `_percent(chips, percent)`: porcentaje entero que redondea 0,5 hacia arriba, con `(chips * percent + 50) // 100`. Lo usan los precios y las apuestas.
- `price(power_up, chips)`: precio del power-up, mínimo 1 ficha.
- `bet_amount(level, chips, paid=0)`: fichas apostadas. Descuenta primero el precio pagado y calcula el porcentaje sobre `chips`, no sobre lo que queda. Lanza `ValueError` si tras pagar no alcanza `MIN_BET`. En all in apuesta todo lo disponible.
- `log_reward(antes, después)`: la recompensa descrita arriba.

### `cards.py`

Las cartas son valores 1–10: el as es 1 y las figuras valen 10.

- `usable_ace(hand)`: hay un as que puede valer 11 sin pasarse de 21.
- `sum_hand(hand)`: total, contando el as como 11 cuando cabe.
- `is_natural(hand)`: exactamente dos cartas, un as y un diez.
- `outcome(hand, dealer, natural)`: +1, 0 o −1 frente al crupier. Pasarse pierde siempre, aunque el crupier también se pase. Aquí está la regla del natural.

### `shoe.py`

- `Shoe(seed)`: seis mazos (312 cartas) barajados con un `Random` propio. `needs_shuffle()` es verdadero cuando quedan 78 cartas o menos, es decir, tras sacar 234. `draw()` saca la carta y `peek()` muestra la próxima sin sacarla.
- `InfiniteShoe(seed)`: muestrea con reemplazo. Guarda ya la próxima carta (`next_card`) para que `peek()` y `draw()` coincidan. Nunca necesita barajar.

Ambos usan una semilla propia: la misma semilla y las mismas decisiones dan la misma partida.

### `powerups.py`

- `PURCHASES`: traduce `Action.BUY_*` al `PowerUp` correspondiente.
- `can_buy(power, chips, level)`: se puede comprar si, tras pagar el precio, quedan fichas para la apuesta ya elegida. Con all in basta con poder cubrir `MIN_BET`.
- `xray(shoe, dealer)`: devuelve `(carta oculta, próxima carta)`.
- `replace_last(hand, shoe)`: cambia la última carta y devuelve `(vieja, nueva)`.
- `loss(stake, shield)`: lo que se pierde: la apuesta completa, o `(stake + 1) // 2` con el escudo activo.

### `observation.py`

`Observation` es un `dataclass` inmutable con lo que ve el asiento que decide: fase, fichas, `seen`, `cooldown`, su apuesta, la apuesta del rival, su mano, la carta visible del crupier, la mano del rival y su power-up. `hole_card` y `next_card` solo se rellenan si tiene X-Ray. **Nunca contiene el orden del zapato.**

`seen` es un conteo por valor (as..10) de las cartas vistas desde el último barajado. Lo usan el conteo Hi-Lo de Monte Carlo y las probabilidades del planificador.

### `events.py`

Un `Event` tiene `kind`, `seat` (`None` para el crupier o la mesa) y `data`. Los tipos válidos están en `KINDS` y cualquier otro lanza `ValueError`:

`round_start`, `bet`, `buy`, `card`, `action`, `replace`, `reveal`, `payout`, `shuffle`.

`to_json()`, `from_json()` y `load_log()` permiten guardar y reproducir una ronda en formato JSON por línea (ejemplo: `tests/data/sample_round.jsonl`). El registro completo es información privada: incluye la carta oculta y las compras. La interfaz lo usa tal cual para animar. Para un agente se debe usar `Observation`.

### `table.py`: el motor

**Clases**
- `Hand`: cartas, nivel de apuesta, power-up comprado, si se usó, cuánto se pagó y si se reemplazó una carta. `natural` es falso si la mano se reemplazó: un 21 tras un Swap es ordinario.
- `Result`: una por asiento y ronda, con `before`, `bet`, `purchase`, `used`, `price`, `outcome`, `delta`, `after`, `ruined`, `reload`, `balance` y `reward`. Siempre se cumple `after = before + delta` y `balance = after + reload`.
- `Table(players, seed, shoe, powers, mode, horizon)`: el motor.

**Modos** (`mode`)
- `"survival"`: termina en la primera ruina. `winner` es el asiento solvente, o `None` si ambos caen en la misma ronda.
- `"fixed"`: dura `horizon` rondas. Al arruinarse, el asiento recarga hasta `INITIAL_CHIPS` y la recarga queda en `reload`, separada de la recompensa. Es el modo de los experimentos.

**Funciones**
- `start_round()`: calcula el orden de asientos, limpia las manos y baraja si hace falta. Lanza `RuntimeError` si hay una ronda abierta.
- `observation()` y `legal_actions()`: lo que recibe el agente del asiento actual. Fuera de turno no hay decisión pendiente.
- `step(action, seconds=0)`: aplica una acción del asiento actual. Una acción ilegal lanza `ValueError` y **conserva el turno**.
- `play_round(agents)`: ronda completa con agentes. Mide el tiempo de cada `act()`, lo guarda en el evento `action` y entrega la recompensa con `end_round()`.
- `history`: una tupla de `Result` por ronda, ordenada por asiento.

**Bloques críticos**

1. *Orden de fases en `step()`.* Cada fase recorre todos los asientos (`turn`) antes de pasar a la siguiente: apuestas → compras → reparto. La compra se decide con la apuesta del propio asiento ya elegida (`can_buy` la necesita). Al terminar la fase de compras se llama a `_deal()`.
2. *`_deal()`.* Reparte dos vueltas (una a cada asiento y una al crupier; la segunda del crupier va oculta). Si el crupier tiene natural liquida de inmediato sin turnos. Si algún asiento tiene X-Ray, lo marca `used = True` al repartir: no es una acción, sus efectos se leen por observación.
3. *`_advance_play()`.* Salta a los asientos que ya no pueden hacer nada. Un asiento con 21 se salta, salvo que conserve un Swap o un Shield sin usar. Aquí se decide cuándo termina la fase de juego.
4. *Conteo `seen`.* La carta oculta del crupier no cuenta hasta `_settle()` (se suma al revelarla). Las cartas descartadas por un Swap sí cuentan, porque ya fueron vistas. Si se rompe, el conteo de Monte Carlo y el planificador pierden fiabilidad.
5. *`_settle()`.* El crupier solo roba si queda alguna mano ordinaria sin pasarse (no natural y sin bust). Calcula la apuesta con `bet_amount(nivel, fichas_antes, pagado)`, aplica el escudo con `loss()`, resta el precio al `delta` y decide ruina, recarga y fin de partida.
6. *Cooldown.* Tras comprar, `cooldown = COOLDOWN_HANDS`. Si no se compró, baja uno por ronda hasta 0. Por eso las 5 manos siguientes quedan bloqueadas y la sexta no.

**Uso rápido**

```python
from agents.basic import BasicAgent
from blackjack.table import Table

mesa = Table(players=1, seed=7, mode="fixed", horizon=100)
while not mesa.finished:
    mesa.play_round([BasicAgent()])
print(mesa.chips, mesa.history[-1])
```

Para decidir paso a paso (como hace la interfaz):

```python
mesa.start_round()
while mesa.phase is not None:
    obs, legal = mesa.observation(), mesa.legal_actions()
    mesa.step(legal[0])
```

### `gym_env.py`

`BlackjackEnv` envuelve una `Table` de un asiento con la API de Gymnasium: cada episodio es una sesión y cada paso una decisión.

- Acciones: índices de `ACTIONS = tuple(Action)`. `info["action_mask"]` marca las legales.
- Observación: diccionario con la fase codificada por `PHASES`, el power-up por `POWERS` y 0 para una carta ausente. El nivel de apuesta va de 1 a 5 y 0 significa que todavía no se apostó.
- Recompensa: cero salvo en el pago de la mano, donde es el `reward` de Kelly. El `Result` va en `info["result"]`.
- `terminated` es la ruina en `survival` y `truncated` es llegar al horizonte en `fixed`.
- `reset(seed=...)` deriva la semilla del zapato, así que repetir las mismas decisiones reproduce la partida.

Los agentes del proyecto **no** usan este adaptador: hablan directamente con `Table`. Existe para quien quiera conectar otras librerías de aprendizaje por refuerzo.
