# Guion de la presentación: Machine Learning vs Planner

Tres expositores, cada uno con bloques completos. Duración aproximada: 12 a 15 minutos.

| Expositor | Bloques | Diapositivas |
|---|---|---|
| **1** | La pregunta, Entorno de juego, Sistema de recompensas | 1 a 5 |
| **2** | Diseño de los agentes, Entrenamiento | 6 a 12 |
| **3** | Diseño experimental, Resultados, Conclusiones, Interfaz | 13 a 22 |

---

# EXPOSITOR 1: Pregunta, entorno y recompensas

## La pregunta

Buenos días. Hoy les mostramos un experimento sobre Blackjack, pero con una variante: se apuesta con fichas y hay power-ups que se pueden comprar.

Nuestra pregunta es sencilla: ¿rinde más un agente que **aprende jugando** o uno que **calcula probabilidades exactas**?

El primero es **Monte Carlo**: aprendizaje por refuerzo, con First-Visit Monte Carlo Control y política épsilon-greedy. El segundo es el **planificador**: búsqueda expectimax y criterio de Kelly. Este no se entrena, calcula.

## Reglas de la mesa

Las reglas: zapato de 6 mazos, 312 cartas, que se baraja cuando quedan 78. El crupier se planta en 17, incluso con un 17 blando. Cada jugador parte con 1.000 fichas y la apuesta mínima es de 100. Si termina una mano con menos de 100, está en ruina. La base es el `Blackjack-v1` de Gymnasium.

Cada ronda tiene tres decisiones. Primero **apostar**: mínimo, 10 %, 25 %, 50 % o all in. Después, si quiere, **comprar un power-up**. Y por último **jugar** la mano: pedir, plantarse o usar el power-up. Al final la mesa calcula el pago.

## Power-ups y su costo

Los power-ups son tres. **X-Ray** cuesta 8 % de las fichas y deja ver la carta oculta del crupier. **Swap** cuesta 5 % y cambia la última carta de la mano, incluso si ya nos pasamos de 21. **Shield** cuesta 7 % y, si la mano se pierde, solo se paga la mitad de la apuesta.

Hay que fijarse en que el costo se cobra aunque la mano se empate o se pierda, y después hay que esperar 5 manos para volver a comprar. Con 1.000 fichas, un X-Ray cuesta 80: casi una apuesta mínima completa.

## Recompensa de Kelly

Para medir qué tan bien juega cada agente usamos la recompensa de Kelly: el logaritmo de las fichas después de la mano dividido por las fichas antes. Incluye el costo del power-up.

¿Por qué logarítmica? Porque castiga más perder que lo que premia ganar lo mismo. Ganar la mitad del capital da +0,41, perder la mitad da −0,69, y perder todo da −6,91. Eso favorece crecer sin arriesgar la ruina.

## Cómo usa la recompensa cada agente

Cada agente usa esa recompensa de forma distinta. Monte Carlo decide, la mesa paga, y con esa recompensa actualiza el valor Q de **todas** las decisiones de la mano. Aprende después de jugar.

El planificador hace lo contrario: antes de decidir estima las probabilidades de ganar, empatar y perder con las cartas que quedan, calcula la recompensa esperada de cada opción y elige la mayor. La recompensa real no la usa. Uno **aprende** de la recompensa, el otro la **anticipa**.

Con esto claro, le paso la palabra a mi compañero, que les explica cómo funciona cada agente por dentro.

---

# EXPOSITOR 2: Agentes y entrenamiento

## Los jugadores

Gracias. Esta tabla resume a los jugadores. Además de nuestros dos agentes, incluimos la estrategia básica solo como referencia.

Monte Carlo decide por mayor Q, aprende la apuesta y la compra, y usa conteo Hi-Lo. El planificador decide por valor esperado exacto, apuesta con Kelly y usa las probabilidades del zapato. La estrategia básica es una tabla fija con las reglas S17, apuesta lo mínimo y nunca compra. En la última fila ven la latencia por ronda de cada uno.

## Monte Carlo: cómo aprende

Monte Carlo mantiene Q de estado y acción, que es la media de las recompensas tras elegir esa acción en ese estado, junto con el número de visitas. Solo cuenta la primera visita de cada par en la mano. Al evaluar se congela: épsilon en cero, sin exploración.

## Planificador: árbol expectimax

El planificador construye un árbol expectimax. Tomemos un ejemplo real: **16 contra un 7 del crupier**, con el zapato completo. Los nodos MAX eligen la acción de mayor valor esperado, y los nodos CHANCE promedian según la probabilidad de cada carta. Plantarse vale −0,475; pedir vale −0,415. Pedir es mejor, aunque ambas pierdan: es el menor de dos males.

## Planificador: apuesta y compra con Kelly

Para la apuesta y la compra usa Kelly. Con el zapato completo estima 43,2 % de ganar, 8,5 % de empatar y 48,3 % de perder. Con 1.000 fichas, la apuesta mínima es la de mejor valor esperado: −9,8, contra −42,8 con el 25 %, −160 con el 50 % y −3.040 en all in.

Y con 1.000 fichas no compra Shield, pero con 250 sí, porque pasa de −101,7 a −37,4. Razona que Shield conviene solo cuando hay poco capital.

## Configuración del entrenamiento

Entrenamos Monte Carlo con **300.000 manos** por variante, en mesa de un solo jugador. Son 5 variantes, según los power-ups disponibles: Base, X-Ray, Swap, Shield y Todos. Cada una con su semilla y checkpoints cada 10.000 manos.

El planificador no se entrena; juega las mismas manos con la misma semilla como referencia. En el gráfico se ve cómo baja épsilon: Monte Carlo explora mucho al inicio y poco al final.

## Métricas de entrenamiento

En la tabla, "estados Q" son las situaciones distintas que Monte Carlo aprendió a valorar. Más power-ups significan más estados con las mismas 300.000 manos, o sea menos experiencia por estado. "Acuerdo" es cuánto coincide con la estrategia básica en 170 manos de prueba; el planificador coincide al 100 %.

## Convergencia y recompensa

En la convergencia se ve que en Base Monte Carlo sube de 58,8 % a 80,6 % de acuerdo, y en Todos de 63,5 % a 81,8 %. Aprende, pero se estanca alrededor del 80 %.

En la recompensa de entrenamiento, más cerca de cero es mejor: Monte Carlo mejora de forma clara, pero el planificador ya parte en un nivel que Monte Carlo no alcanza.

Ahora mi compañero les cuenta cómo los comparamos y qué resultó.

---

# EXPOSITOR 3: Experimento, resultados, conclusiones e interfaz

## Qué comparamos

Gracias. Hicimos tres comparaciones. Primero un **control**: zapato infinito y sin power-ups, para validar que los agentes funcionan en un juego conocido. Segundo, **mesas separadas**: cada agente en su propia mesa en las 5 variantes, para medir cuánto pierde cada uno. Y tercero, el **duelo**: los dos en la misma mesa, y gana quien no se arruina primero.

En las tres usamos 30 réplicas de 10.000 rondas, con semillas distintas a las del entrenamiento y Monte Carlo congelado. Las métricas llevan intervalo de confianza del 95 %: retorno por ficha apostada, log-reward por mano, ruinas cada 10.000 rondas y porcentaje de duelos ganados.

## Control

En el control, el planificador da exactamente los mismos resultados que la estrategia básica: −4,83 % por ficha y 49 ruinas. Eso valida que está bien implementado.

Monte Carlo pierde más, −7,81 % por ficha, y se arruina 85 veces, casi el doble. En log-reward quedan empatados, −33,2 contra −33,6, porque con una apuesta mínima del 10 % del capital la ruina pesa más que la ventaja por mano.

## Mesas separadas

En mesas separadas, el planificador pierde menos por ficha en todas las variantes: entre −4,3 % y −4,9 %, mientras que Monte Carlo pierde entre −7,5 % y −8,5 %. En log-reward el patrón es más matizado: el planificador gana con claridad en Shield y en Todos, pero con X-Ray Monte Carlo sale mejor. Esa es una de nuestras preguntas abiertas.

## Duelo

En el duelo, el planificador gana entre el 63 % y el 77 % de los duelos. Monte Carlo gana entre el 23 % y el 37 %, y su mejor resultado es con todos los power-ups. Un duelo dura en promedio entre 72 y 116 rondas.

## Comportamiento

Monte Carlo apuesta más del mínimo en el 12 % de las manos; el planificador casi nunca. El planificador compra solo Shield, en el 1,8 % de las manos, porque X-Ray y Swap no compensan su costo. Monte Carlo compra en el 1,5 %.

## Hallazgos

Tres hallazgos. Primero, **calcular le gana a aprender** cuando se conoce el modelo del juego: el planificador pierde menos por ficha en todas las variantes y gana la mayoría de los duelos.

Segundo, con una apuesta mínima alta **sobrevivir importa más** que la ventaja por mano, y Shield es el único power-up que compensa su costo.

Tercero, Monte Carlo **descubre por sí solo** que Shield conviene con poco capital, pero juega peor las manos: 77 a 82 % de acuerdo con la estrategia básica.

## Limitaciones

Con gamma igual a 1, todas las decisiones de la mano reciben la misma recompensa, así que una mala jugada castiga también a la apuesta. Más power-ups significan menos visitas por estado. Las ventajas de X-Ray y Swap del planificador son constantes aproximadas, no salen del árbol. Y la casa sigue ganando: ningún agente termina con más fichas.

Dejamos abierta una pregunta: por qué con X-Ray Monte Carlo tiene mejor log-reward pese a perder más por ficha.

## Interfaz y demostración

Para terminar, la interfaz. Hay tres modos: jugar uno mismo, ver a un agente, o ver a los dos en la misma mesa. Se elige la baraja, el crupier y el límite de manos, y al final se muestran las estadísticas de cada jugador. Los agentes usan el modelo de Monte Carlo entrenado con todos los power-ups.

Les mostramos ahora el duelo: Machine Learning contra Planner en la misma mesa.

*(Demostración en la GUI. Si no hay captura en `img/captura_duelo.png`, mostrar la ejecución en vivo con `python play.py`.)*

Eso es todo. Gracias, ¿hay preguntas?

---

## Posibles preguntas del público

- **¿Por qué el planificador no usa la recompensa real?** (Expositor 2) Porque ya conoce las probabilidades; calcula la esperada antes de decidir y no necesita aprender de la experiencia.
- **¿Por qué Monte Carlo se estanca en 80 % de acuerdo?** (Expositor 2) Con gamma 1 todas las decisiones de la mano reciben la misma recompensa, y con más power-ups hay más estados con las mismas manos.
- **¿Por qué la estrategia básica no es un competidor?** (Expositor 3) Es solo referencia: no apuesta ni compra, y el planificador la replica exactamente en el control.
- **¿Cuál es el límite del planificador?** (Expositor 3) Las ventajas de X-Ray y Swap son constantes aproximadas, no salen del árbol expectimax.
