# Plan de trabajo

Adaptar el Blackjack de Gymnasium, agregar fichas y power-ups, entrenar los agentes y verlos competir.

## Cómo usar este plan

El trabajo se divide en **tres bloques**, uno por persona. Cada bloque agrupa fases que dependen entre sí y se hacen en orden.

| Bloque | Fases, en orden | Estado | Puede avanzar mientras tanto con |
|---|---|---|---|
| Común | 0 Contratos y reglas | **Lista** | |
| **A · Juego** | 1 Juego base → 2 Fichas → 3 Power-ups | Pendiente | No depende de otros |
| **B · Agentes** | 4 Monte Carlo → 5 Planificador → 7 Evaluación | Pendiente | `Blackjack-v1` y reglas de la fase 0, hasta que A termine |
| **C · Visual** | 6 Gráficos → 8 Duelo y entrega | Pendiente | Ronda de ejemplo y agente aleatorio |

**Puntos de encuentro:**

1. Cuando A termina, B conecta sus agentes a la mesa y C conecta la interfaz.
2. La fase 8 necesita los agentes entrenados de B. El informe y la exposición son de todo el equipo.

**Pendiente que no bloquea:** nombres de los power-ups.

**Ojo con las fases 4 y 5:** hay muchísimos estados posibles y habrá que resumirlos (por ejemplo, con un conteo de cartas).

---

## Fase 0: Contratos y reglas

**Objetivo:** que todos programen contra las mismas definiciones.

- [x] 0.1 Cerrar las reglas abiertas (ver tabla).
- [x] 0.2 Definir las acciones: pedir, plantarse, apostar, comprar, usar y pasar.
- [x] 0.3 Definir las fases de una ronda: apuesta, compra, reparto, turnos, uso, crupier y pago.
- [x] 0.4 Definir la observación en `blackjack/observation.py`.
- [x] 0.5 Definir la interfaz de agente en `agents/base.py`: `act(observation, legal_actions)` y `end_round(reward)`.
- [x] 0.6 Definir el registro de eventos (qué pasó, en orden), que usarán la interfaz y la evaluación.
- [x] 0.7 Crear un agente aleatorio y un registro de ejemplo para probar sin las demás fases.

### Reglas

| Tema | Decisión |
|---|---|
| Naturales | Ganan a un 21 de más cartas; natural contra natural es empate. Pago 1:1 |
| Crupier | S17; revisa su blackjack antes de los turnos |
| Fichas iniciales | 1.000 por agente |
| Apuesta | Variable, la elige el agente: mínimo 10, hasta all-in |
| Niveles de apuesta | Mínimo (10), 10 %, 25 %, 50 % de las fichas y all-in |
| PU1 (Rayos X) | Muestra la carta oculta y la próxima del zapato antes de cada decisión; solo al comprador |
| PU2 (Reemplazo) | Sobre cualquier última carta, incluida la inicial y la que pasa de 21 |
| PU3 (Escudo) | El agente decide en qué momento de la mano activarlo. Si pierde con él activo, pierde la mitad; si gana, cobra normal; si no lo usa, se pierde |
| Precios | Porcentaje de las fichas actuales, redondeado (mínimo 1): Rayos X 8 %, Escudo 7 %, Reemplazo 5 % |
| Límite de compra | Tras comprar un power-up, hay que jugar 5 manos antes de comprar otro |
| Información del rival | La apuesta es visible; el power-up comprado es oculto. El orden de apuesta se alterna con la posición |
| Información del zapato | Ambos agentes ven las cartas ya salidas |
| Objetivo de los agentes | Crecer sin arruinarse: maximizar el crecimiento logarítmico del capital (Kelly) |
| Cartas del rival | Boca arriba |
| Carta descartada | La ven ambos y cuenta como salida |
| Orden de decisión | Primero se apuesta, después se compra, antes del reparto |
| All-in con power-up | Se paga el power-up y se apuesta el resto |
| Menos de 10 fichas en el duelo | Termina la partida y gana el otro |

**Terminada cuando:** el equipo aprueba las reglas y las interfaces están escritas.

## Fase 1: Juego base

**Objetivo:** reemplazar el entorno de un jugador y baraja infinita.

- [ ] 1.1 `cards.py`: evaluación de manos.
- [ ] 1.2 `shoe.py`: 6 mazos con corte al 75 % y baraja con reemplazo, ambos con semilla.
- [ ] 1.3 `table.py`: uno o dos jugadores, posiciones alternadas y crupier S17.
- [ ] 1.4 `gym_env.py`: adaptador de un jugador.
- [ ] 1.5 `agents/basic.py`: estrategia básica de referencia.
- [ ] 1.6 Pruebas: ases, empates, S17, corte, conservación de cartas y cartas ocultas.

**Terminada cuando:** las pruebas pasan y se simulan 100.000 manos sin errores.

## Fase 2: Sistema de fichas

**Objetivo:** que cada jugador administre su capital.

- [ ] 2.1 Capital inicial de 1.000 fichas y apuesta variable: mínimo 10, 10 %, 25 %, 50 % o all-in.
- [ ] 2.2 Pagos 1:1 sobre lo apostado: ganar +apuesta, empatar 0, perder −apuesta.
- [ ] 2.3 Compras de power-ups, rechazadas si no alcanza el saldo para el precio y la apuesta (el all-in descuenta antes el precio).
- [ ] 2.4 Historial por ronda: apuesta, compra, resultado y saldo.
- [ ] 2.5 Dos modos: supervivencia (termina con menos de 10) y horizonte fijo (al quedar con menos de 10 se registra la ruina y se recarga el capital).
- [ ] 2.6 Pruebas de saldo, compras y ruina.

**Terminada cuando:** el saldo final coincide siempre con la suma del historial.

## Fase 3: Power-ups

**Objetivo:** tres ventajas compradas con fichas. Máximo una por mano, de un solo uso y sin acumular, con 5 manos de espera entre compras.

| ID | Nombre | Efecto | Precio | Por decidir |
|---|---|---|---|---|
| PU1 | *Por definir* (Rayos X) | Ver la carta oculta y la próxima del zapato | 8 % de las fichas | Nombre |
| PU2 | *Por definir* (Reemplazo) | Cambiar la última carta recibida, incluida la inicial | 5 % de las fichas | Nombre |
| PU3 | *Por definir* (Escudo) | Perder solo la mitad de la apuesta, si se activa | 7 % de las fichas | Nombre |

- [ ] 3.1 Usar los ID en el código y dejar los nombres visibles en un archivo de configuración.
- [ ] 3.2 Implementar cada power-up en `powerups.py`, activable por separado.
- [ ] 3.3 Integrarlos con las fases de la ronda y las fichas.
- [ ] 3.4 Con PU2, no cerrar una mano pasada de 21 hasta que el jugador decida.
- [ ] 3.5 Pruebas de compra, uso único, efecto y pago.

**Terminada cuando:** cada power-up funciona solo y el juego base no cambia al desactivarlos.

## Fase 4: Agente Monte Carlo

**Objetivo:** aprender jugando.

- [ ] 4.1 First-Visit MC Control con política epsilon-greedy en `mc_control.py`.
- [ ] 4.2 Validar primero con `Blackjack-v1` de Gymnasium.
- [ ] 4.3 Guardar y cargar la tabla Q.
- [ ] 4.4 Ampliar el estado y las acciones para los power-ups.
- [ ] 4.5 Recompensa: logaritmo del capital final de la mano sobre el inicial, incluyendo el precio pagado.
- [ ] 4.6 Aprender la apuesta según el saldo (por tramos) y un conteo de cartas.

**Terminada cuando:** en el juego base su política se acerca a la estrategia básica.

## Fase 5: Agente planificador

**Objetivo:** calcular la mejor acción en cada turno, sin entrenamiento.

- [ ] 5.1 Árbol MAX/CHANCE (expectimax) en `planner.py`.
- [ ] 5.2 Modo con reemplazo y modo con conteo de cartas no vistas.
- [ ] 5.3 Caché de estados y medición del tiempo por decisión.
- [ ] 5.4 Valorar la compra y el uso de cada power-up.
- [ ] 5.5 Elegir la apuesta con un criterio que considere el riesgo (por ejemplo, Kelly), no solo la ganancia esperada.

**Terminada cuando:** con reemplazo reproduce la estrategia óptima y su latencia está medida.

## Fase 6: Interfaz gráfica

**Objetivo:** rediseñar la vista en Pygame, separada de las reglas. Dibuja a partir del registro de eventos.

- [ ] 6.0 Agregar `pygame` a `requirements.txt` (`gymnasium[toy-text]==1.4.0`).
- [ ] 6.1 Boceto de la mesa: crupier arriba y dos puestos abajo.
- [ ] 6.2 Cartas, fichas, saldo y apuesta.
- [ ] 6.3 Botones para apostar (incluido all-in), pedir, plantarse, comprar y usar power-ups.
- [ ] 6.4 Animaciones de reparto, giro de la carta oculta y pago.
- [ ] 6.5 Modo **humano contra crupier**.
- [ ] 6.6 Modo **espectador** con pausa y velocidad, probado con el registro de ejemplo.

Ubicación propuesta: carpeta `ui/`. `play.py` queda como punto de entrada.

**Terminada cuando:** se puede jugar una sesión completa solo con el ratón.

## Fase 7: Entrenamiento y evaluación

**Objetivo:** obtener resultados comparables.

- [ ] 7.1 Control: ambos agentes con reemplazo y la misma observación.
- [ ] 7.2 Piloto para medir el costo de cómputo. Revisar con él los precios y el límite de 5 manos.
- [ ] 7.3 Entrenar MC hasta 300.000 manos por variante (base, PU1, PU2 y PU3), guardando puntos intermedios.
- [ ] 7.4 Congelar las políticas (epsilon = 0) y usar semillas nuevas.
- [ ] 7.5 Evaluar 30 réplicas de 10.000 rondas, en mesas separadas y en mesa compartida.
- [ ] 7.6 Medir retorno con IC del 95 %, aprendizaje, latencia, memoria, capital y ruina, además de la distribución de apuestas y el retorno por ficha apostada.

**Terminada cuando:** un solo comando regenera las tablas y los gráficos.

## Fase 8: Duelo visual y entrega

**Objetivo:** ver a los dos agentes enfrentados.

- [ ] 8.1 Cargar la política entrenada de MC y el planificador en la misma mesa.
- [ ] 8.2 Mostrar por agente: saldo, decisión, power-up usado y tiempo de decisión.
- [ ] 8.3 Marcador y gráfico del capital en vivo.
- [ ] 8.4 Repetir una partida con su semilla.
- [ ] 8.5 Informe, instrucciones de ejecución y exposición.

**Terminada cuando:** la demostración se ejecuta con un comando desde una instalación limpia.

> Una partida visual es solo una demostración. Las conclusiones salen de la fase 7.
