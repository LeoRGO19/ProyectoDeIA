# Presentación: Machine Learning vs Planner

Plan de la presentación de resultados: qué muestra cada diapositiva y de dónde salen sus datos.

## Archivos y compilación

La presentación está en LaTeX con Beamer (tema Metropolis), en la carpeta `presentacion/`:

| Archivo | Contenido |
|---|---|
| `presentacion.tex` | Las diapositivas |
| `presentacion.pdf` | La presentación compilada |
| `generar_datos.py` | Lee `experiments/artifacts/` y escribe `datos/` |
| `datos/numeros.tex` | Una macro `\dato{clave}` por cada número citado en el texto. No se edita a mano |
| `datos/*.dat` | Tablas de los gráficos de pgfplots |
| `img/` | Capturas de la interfaz. La del duelo va en `img/captura_duelo.png` |

```bash
python presentacion/generar_datos.py           # después de reentrenar o reevaluar
cd presentacion && latexmk -xelatex presentacion.tex
```

Se compila con XeLaTeX. Necesita los paquetes `beamertheme-metropolis`, `fira`, `pgfplots` y `listings`.

`generar_datos.py` también calcula, con el código del planificador, los dos ejemplos de la sección de agentes: el árbol expectimax de 16 contra un 7 y las utilidades de Kelly para apostar y comprar Shield.

Si `img/captura_duelo.png` existe, la diapositiva 22 la muestra; si no, muestra un recuadro reservado.

## Criterios

1. **Código solo cuando ayuda a entender el funcionamiento interno.** Hay dos fragmentos: la actualización First-Visit de Monte Carlo y la utilidad de Kelly del planificador. Se leen con `\lstinputlisting` desde el archivo del repositorio, sin reescribirlos, y se muestran sin ruta ni números de línea. Si una de esas funciones cambia de línea, hay que actualizar el rango en `presentacion.tex`.
2. **Diagramas donde aclaran más que el código**: las fases de la ronda, el flujo de la recompensa, el aprendizaje por episodio, el árbol expectimax y el diseño experimental se dibujan con TikZ.
3. **Los gráficos dicen qué miden**: título, ejes con su unidad, variantes con su nombre (Base, X-Ray, Swap, Shield, Todos) y, cuando corresponde, cuál valor es mejor.
4. **Los números salen de los artefactos o del código, no se escriben a mano.** Resultados: `experiments/artifacts/report/summary_metrics.json`. Entrenamiento: `experiments/artifacts/models/<variante>/training_log_*.json`.
5. **Todos los resultados corresponden a las reglas vigentes** (`MIN_BET = 100`, `INITIAL_CHIPS = 1000`). Ver [Consistencia de los datos](#consistencia-de-los-datos).
6. **Los porcentajes de los power-ups se presentan como costo**: el porcentaje de las fichas al abrir la ronda, cobrado aunque la mano empate o se pierda.
7. **X-Ray se presenta como "ve la carta oculta del crupier".** En el código también muestra la próxima carta del zapato (así lo definía `PLAN.md`), y los resultados se obtuvieron con esa regla. Por decisión del equipo, la presentación no lo menciona y el juego no se modificó.
8. Se compara a Monte Carlo (machine learning) con el planificador. La estrategia básica aparece solo como referencia.

## Estructura

9 apartados y 22 diapositivas, más la portada y las portadas de sección. La portada lleva a los autores en orden alfabético por apellido, la Universidad de Concepción y el curso de Inteligencia Artificial.

| Apartado | # | Diapositiva | Contenido |
|---|---|---|---|
| Introducción | — | Portada | **Machine Learning vs Planner** |
| | 1 | La pregunta | ¿Rinde más un agente que aprende jugando o uno que calcula probabilidades exactas? |
| Entorno de juego | 2 | Reglas de la mesa | 6 mazos, crupier en 17, 1.000 fichas, apuesta mínima de 100, ruina. Diagrama de las tres decisiones de la ronda |
| | 3 | Power-ups y su costo | X-Ray (8 %), Swap (5 %) y Shield (7 %) de las fichas; uno por mano y 5 manos de espera |
| Sistema de recompensas | 4 | Recompensa de Kelly | Fórmula, piso de 1 ficha, recarga excluida y ejemplos de por qué es logarítmica |
| | 5 | Cómo usa la recompensa cada agente | Diagrama: Monte Carlo aprende de *r* después de jugar; el planificador anticipa E[*r*] antes de decidir |
| Diseño de los agentes | 6 | Los jugadores | Tabla comparativa, con latencia por ronda |
| | 7 | Monte Carlo: cómo aprende | Diagrama de una mano y fragmento de la actualización First-Visit |
| | 8 | Planificador: árbol expectimax | Diagrama MAX/CHANCE con el ejemplo 16 contra 7 calculado por el planificador |
| | 9 | Planificador: apuesta y compra con Kelly | Fragmento de la utilidad de Kelly y tablas: cuánto apostar con 1.000 fichas y cuándo conviene Shield (1.000 frente a 250 fichas) |
| Entrenamiento | 10 | Configuración | 300.000 manos, 5 variantes y gráfico del decaimiento de ε |
| | 11 | Métricas de ambos agentes | Monte Carlo: estados, acuerdo inicial y final, manos/s y tiempo. Planificador: manos/s y ms por decisión |
| | 12 | Convergencia | Acuerdo con la estrategia básica por variante frente al 100 % del planificador |
| | 13 | Recompensa durante el entrenamiento | Log-reward por ventana de 5.000 manos, Monte Carlo frente al planificador, en Base y Todos |
| Diseño experimental | 14 | Qué comparamos | Diagrama de las tres pruebas (control, mesas separadas y duelo), la pregunta que responde cada una y la configuración común |
| Resultados | 15 | El planificador juega perfecto; Monte Carlo no | Tabla del control con el mejor valor en negrita: el planificador iguala a la estrategia básica; Monte Carlo se arruina el doble porque apuesta más del mínimo |
| | 16 | El planificador pierde menos en todas las variantes | Barras de pérdida por ficha y de log-reward de los dos agentes (sin la estrategia básica), con IC del 95 %, el promedio de cada uno y las barras con Shield destacadas |
| | 17 | El planificador gana 2 de cada 3 duelos | Barras apiladas de duelos ganados por variante; cada duelo vale 3,3 %, así que las variantes no se ordenan entre sí |
| | 18 | Por qué pierde Monte Carlo: apuesta de más | Barras de manos con apuesta mayor al mínimo, tabla de compras por variante y la relación entre apostar de más y arruinarse |
| Conclusiones | 19 | Hallazgos | Respuesta a la pregunta de la diapositiva 1 y cuatro conclusiones |
| | 20 | Limitaciones y trabajo futuro | γ = 1, más estados con las mismas manos, constantes aproximadas, ventaja de la casa, la pregunta abierta de X-Ray y trabajo futuro |
| Demostración: la interfaz | 21 | Interfaz | Modos, opciones y dos capturas de los menús |
| | 22 | Machine Learning vs Planner en la misma mesa | Pantalla de resultados finales de un duelo de 100 manos, con la aclaración de que una sola partida depende de la suerte |

## Consistencia de los datos

En el commit `042b482`, `MIN_BET` pasó de 10 a 100 y los modelos se reentrenaron. La evaluación (`evaluation_results.json`), en cambio, era del commit `21a53bd` y se había hecho con `MIN_BET = 10`: se apostaban unas 10 fichas por ronda y se evaluaban modelos anteriores (2532 estados en `all`, frente a los 2557 del modelo actual). Las tablas y figuras del informe mezclaban así dos reglas distintas.

Correcciones:

- `experiments/analyze.py`: la etiqueta de la apuesta mínima en la tabla y en `bet_distribution.png` se toma de `MIN_BET`; antes decía "Mín ($10)".
- `experiments/evaluate.py`: el comentario del modo supervivencia dice `MIN_BET` en lugar de "10 fichas".
- Se reejecutaron `python -m experiments.evaluate` y `python -m experiments.analyze` con los modelos actuales (2557 estados en `all`). La presentación usa solo esos resultados.
- Con la regla nueva cambia el relato: antes el planificador ganaba el 97 % de los duelos y nadie compraba; ahora gana el 63–77 % y Shield sí se compra.
- `docs/agents/README.md` se actualizó con el comportamiento de compra y apuesta del modelo actual.

## Interfaz

La interfaz ya no muestra "dealer": dice "crupier" en la pantalla de elección, el subtítulo de la pantalla de modo, la etiqueta de las mesas y la placa bajo la foto del crupier. El texto estaba dentro de las imágenes (`assets/screens/dealer_bg.png`, `assets/screens/mode_bg.png`, `assets/table/table_1p.png`, `assets/table/table_2p.png`, `assets/ui/plate_dealer.png` y `plate_dealer_active.png`), que se editaron con las fuentes del proyecto. El resto de la interfaz sigue en inglés.
