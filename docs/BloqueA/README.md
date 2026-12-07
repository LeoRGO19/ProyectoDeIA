# Bloque A · Juego

La mesa admite uno o dos asientos contra un crupier común. Cada jugador tiene 1.000 fichas al empezar. El primer asiento rota en cada ronda, tanto para apostar como para comprar, recibir cartas y jugar.

## Ejecutar y verificar

Desde la raíz del repositorio, con Python 3.10 o posterior y el entorno virtual activado:

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python -m tests.simulate_block_a
```

La simulación ejecuta cuatro sesiones de 25.000 rondas con dos asientos. Cruza ambos zapatos con dos configuraciones de ventajas (desactivadas y las tres disponibles). Usa un agente básico y uno aleatorio, comprueba cada saldo y cuenta las cartas del zapato finito al cerrar cada ronda.

## Jugar desde Python

```python
from agents.basic import BasicAgent
from agents.random_agent import RandomAgent
from blackjack.table import Table

mesa = Table(players=2, seed=2026, mode="fixed", horizon=100)
agentes = [BasicAgent(), RandomAgent(seed=42)]
while not mesa.finished:
    resultados = mesa.play_round(agentes)
print(mesa.chips)
```

Para tomar una decisión por vez, llamar a `start_round()`. Mientras `phase` tenga valor, el asiento indicado por `seat` recibe `observation()` y `legal_actions()`. Entregar la acción a `step(action)`. Un intento ilegal genera `ValueError` y conserva el turno. La comprobación de blackjack del crupier, el reparto, la revelación y los pagos son automáticos. Con `play_round`, cada agente recibe además `end_round(reward)`.

## Cartas, visibilidad y estrategia

- `blackjack/cards.py` evalúa el as como 11 mientras quepa en 21. El natural son las dos cartas originales, as y diez. Gana a cualquier otro 21, empata con otro natural y paga 1:1. Un 21 tras reemplazar una carta es ordinario.
- `blackjack/shoe.py` ofrece `Shoe(seed)` con seis mazos y corte tras extraer 234 cartas. La mesa baraja al empezar la ronda siguiente. Para muestrear con reemplazo, pasar `shoe=InfiniteShoe(seed)` al constructor de la mesa. En ambos zapatos `peek()` conserva la próxima extracción.
- El crupier comprueba su natural antes de los turnos y se planta en 17 suave. Revela su carta oculta incluso cuando todos se pasan. Solo pide si alguna mano ordinaria sigue en juego.
- La observación de cada asiento incluye ambas manos visibles, las apuestas declaradas, las fichas propias al abrir la ronda y diez conteos de cartas públicas desde el último barajado. La carta oculta entra en el conteo al revelarse. Una carta descartada sigue contando.
- `agents/basic.py` apuesta el mínimo y pasa en la compra. Aplica estrategia básica multibaraja S17 restringida a pedir y plantarse. Por ejemplo, se planta con 12 duro ante 4–6 y pide con 18 suave ante 9, diez o as.

## Fichas, resultados y modos

Primero se declara el nivel de apuesta, luego se compra. Las apuestas posibles son 10 fichas, 10 %, 25 %, 50 % o todo el saldo. Los porcentajes se calculan sobre el capital inicial de esa ronda, redondeando las mitades hacia arriba. Una compra exige cubrir el precio y la apuesta. En all-in se descuenta primero el precio y deben quedar al menos 10 fichas para apostar.

`history` conserva una tupla de objetos `Result` por ronda, ordenada por asiento. Cada resultado indica la apuesta efectiva, la compra, su uso y precio, el resultado frente al crupier (+1, 0 o −1), la variación neta, los saldos y la recompensa. El pago de una victoria es la apuesta y el empate devuelve la apuesta. El coste de compra se cobra en ambos casos.

| Campo | Interpretación |
|---|---|
| `before`, `delta`, `after` | Capital al abrir, variación del juego incluida la compra y capital al cerrar. `after = before + delta`. |
| `ruined`, `reload`, `balance` | Ruina por debajo de 10, aporte para recargar y saldo disponible para seguir. `balance = after + reload`. |
| `reward` | Logaritmo natural de `max(after, 1) / before`, calculado antes de recargar. |

En `mode="survival"` la primera ruina cierra la partida. En duelo, `winner` identifica al asiento solvente. Si ambos caen en la misma ronda, queda en `None` (empate). En `mode="fixed"` se exige un `horizon` positivo en rondas. Cada ruina se registra y el asiento recarga hasta 1.000 fichas. Las recargas quedan separadas de la recompensa.

## Power-ups

`powers=()` desactiva todas las ventajas. Para habilitar una sola, por ejemplo, usar `powers=[PowerUp.REPLACE]`. Los nombres de presentación están en `blackjack/powerup_names.json`. El código, los registros y las configuraciones de los agentes emplean los ID de la fase 0.

| ID | Compra | Decisión y efecto |
|---|---|---|
| pu1 | 8 % | Rayos X se activa para la mano. Solo su comprador recibe la oculta y la próxima carta real antes de cada decisión de juego. |
| pu2 | 5 % | Reemplazo cambia la última carta, incluida la segunda inicial. Si el jugador se pasa y aún lo conserva, puede usarlo o plantarse y aceptar la pérdida. |
| pu3 | 7 % | Escudo se activa durante el turno antes de cerrar la mano. Una pérdida cuesta media apuesta, redondeada hacia arriba si es impar. Las victorias y empates conservan su pago habitual. |

Toda compra cuesta al menos una ficha. Se permite una ventaja por mano y caduca al pagar. Después de comprar, las cinco rondas completas siguientes bloquean nuevas compras. La sexta vuelve a permitirlas. El tiempo de espera es independiente por asiento.

## Eventos e interfaz Gymnasium

`mesa.events` contiene el registro ordenado de la ronda actual o recién terminada. Copiarlo antes de iniciar otra. Cada `Event` se serializa con `to_json()`. El registro completo sirve al espectador y contiene información privada, incluida la carta con `hidden=True` y las compras. Para una vista de jugador, usar su `Observation`. El evento `replace` indica la carta descartada y la nueva. En `payout`, `delta` incluye el precio, `chips` es el saldo anterior a la recarga y `reload` es el aporte posterior.

`blackjack.gym_env.BlackjackEnv` adapta la misma mesa a un solo asiento. Acepta `replacement`, `powers`, `mode` y `horizon`. Cada episodio representa una sesión y cada paso una decisión. `reset(seed=...)` reproduce la secuencia al repetir las mismas decisiones. La observación es un diccionario. La fase se codifica según `PHASES`, el power-up según `POWERS`, y una carta opcional ausente vale 0. Los niveles de apuesta van de 1 a 5 en el orden de `ACTIONS` y 0 indica que todavía no se apostó.

```python
from blackjack.gym_env import BlackjackEnv

env = BlackjackEnv(mode="fixed", horizon=20)
obs, info = env.reset(seed=7)
while True:
    action = env.action_space.sample(mask=info["action_mask"])
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        break
```

Los índices de acción corresponden a `ACTIONS`. La máscara indica cuáles son legales en el estado actual. Un pago entrega la recompensa de Kelly y `info["result"]`. Los demás pasos devuelven recompensa cero. La ruina en supervivencia produce `terminated` y alcanzar el horizonte produce `truncated`.
