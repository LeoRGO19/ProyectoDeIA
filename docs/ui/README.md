# `play.py` y `ui/`: la interfaz

Interfaz en pygame (se usa `pygame-ce`). Dibuja y anima lo que ocurre en `Table`; no contiene reglas del juego. Si la mesa dice que algo pasó, la interfaz lo anima.

Los gráficos y sonidos están en `assets/` y no se documentan aquí.

## Ejecución

`play.py` lee `--skip`, `--seed` y `--rounds`, crea la `App`, guarda esas opciones en `app.settings` y arranca con `IntroScene` o, con `--skip`, con `ModeScene`.

## Flujo de pantallas

```
IntroScene → ModeScene → DeckScene → DealerScene → LimitScene → GameScene → EndScene → ModeScene
```

`LimitScene` se salta si se pasó `--rounds`. Cada pantalla es una subclase de `Scene` y la interfaz cambia entre ellas con `app.goto(scene)`, que hace un fundido.

## Archivos

| Archivo | Contenido |
|---|---|
| `app.py` | Ventana, bucle principal, escalado y cambio de pantallas |
| `resources.py` | Carga y caché de imágenes, fuentes y sonidos |
| `widgets.py` | Botones y opciones reutilizables |
| `menus.py` | Todas las pantallas excepto la mesa |
| `game.py` | La mesa: `GameScene` |

### `app.py`

- `Settings`: lo elegido en los menús (modo, baraja, crupier, semilla, límite de manos). Lo leen `GameScene` y el resto de pantallas.
- `Scene`: base con `handle(ev)`, `update(dt)` y `draw(surf)`.
- `App`: dibuja siempre en un lienzo de **1280 × 720** y lo escala a la ventana conservando la proporción, con barras si hace falta. `to_canvas(pos)` convierte las coordenadas del ratón a ese lienzo, y es lo que permite que la interfaz se ajuste a cualquier tamaño. `F11` alterna pantalla completa y `M` silencia la música.
- `App.run(first)`: bucle principal con paso de tiempo `dt` y fundido entre pantallas.

### `resources.py`

- `Resources`: un único objeto compartido. `image(ruta, escala)` carga y guarda en caché, `font(tipo, tamaño)` y `text(...)` dibujan texto, y `play(nombre)` reproduce un sonido. Si hay varias variantes (`nombre.ogg`, `nombre_1.ogg`…), elige una al azar.
- `mouse_pos()` y `set_view()`: el ratón en coordenadas del lienzo, no de la ventana. Todos los botones usan `mouse_pos()` y calculan el resaltado en cada fotograma.

### `widgets.py`

- `ImageButton`: botón con cuatro estados (normal, resaltado, pulsado, deshabilitado) tomados de una carpeta de `assets/`.
- `ImageToggle`: tarjeta seleccionable.
- `Choice` y sus subclases (`RowChoice`, `ChipChoice`, `DrinkChoice`, `TextChoice`): filas del menú lateral de apuesta y de compra del modo humano.

### `menus.py`

- `IntroScene`: título y texto en perspectiva. Solo se salta con `Enter`.
- `ModeScene`, `DeckScene`, `DealerScene`: eligen modo, baraja y crupier y guardan la elección en `Settings`.
- `LimitScene`: el número de manos se teclea; `Enter` confirma. Vacío significa sin límite y 0 se rechaza.
- `EndScene`: estadísticas finales en tres bloques: resultados, apuestas y power-ups. `blocks()` arma las filas y `draw_block()` las dibuja. Recibe una lista con un diccionario por jugador, que arma `GameScene.finish()`.

### `game.py`: `GameScene`

Es el archivo más grande. Conviene entenderlo en cinco piezas.

**1. Eventos a animaciones (el director).** `Table` produce eventos (`bet`, `card`, `payout`…) de golpe, pero la interfaz tiene que mostrarlos uno tras otro. `enqueue_events(events)` convierte cada evento en un paso de la cola `self.queue` con una duración y una función `on_bet`, `on_card`, `on_action`, `on_replace`, `on_reveal`, `on_payout`… `update()` saca un paso, lo ejecuta y espera su duración. **La mesa ya está en su estado final mientras la pantalla aún anima**: por eso las funciones `on_*` no leen el estado de la mesa, usan los datos del evento.

**2. Quién decide.** `decide()` se llama solo cuando no hay animaciones pendientes.
- Fuera de ronda: si la partida terminó o se alcanzó el límite de manos, llama a `finish()`. Si no, en modo espectador empieza otra ronda.
- Si le toca a un agente, espera un tiempo de reflexión, llama a `agent.act()` y aplica la acción con `do_step()`.
- Si le toca a una persona, no hace nada: las acciones llegan por los botones.

`do_step()` aplica la acción en `Table`, encola los eventos nuevos y, si terminó la mano, entrega la recompensa a los agentes con `end_round()`.

**3. Modo humano: comprar antes de apostar.** La mesa exige apostar primero y comprar después, pero la interfaz deja elegir el power-up antes. Se guarda en `pre_buy` y, cuando `decide()` llega a la fase de compra, aplica esa acción (o `BUY_NONE`). El menú de compra se omite si el jugador está en espera (`cooldown > 0`) o no puede pagar.

**4. Estadísticas.** `new_stats()` crea el contador de un asiento y `record(seat, result, name)` lo actualiza al pagar cada mano: ganadas, perdidas, empates, blackjacks, pasadas de 21, nivel de apuesta (leído de `table.hands[seat].level`), power-up comprado, usado y fichas gastadas. El tiempo de decisión de los agentes sale del evento `action` (`seconds`). `finish()` suma y pasa todo a `EndScene`.

**5. Fin de partida.** Termina cuando alguien se arruina (modo `survival` de la mesa) o al llegar a `self.limit`. En el segundo caso, con dos agentes, gana quien tenga más fichas.

**Otras piezas**
- `CardSprite`: una carta con animación de movimiento y de giro. `Seat`: los datos de dibujo de un asiento.
- Un Swap descarta la carta vieja hacia el zapato (`self.leaving`) y reparte una nueva.
- Con X-Ray el humano ve la carta oculta translúcida y un recuadro «NEXT CARD».
- Los controles del espectador (más lento, pausa, más rápido, reiniciar) cambian `speed_i` o reinician la partida; `SPEEDS` son los multiplicadores de tiempo.

### Puntos a tener en cuenta

- El modelo de Monte Carlo que cargan los agentes está fijado en `MODEL` (`experiments/artifacts/models/all/mc_all_final.json`). Si no existe, la interfaz no podrá crear ese agente.
- El zapato de 312 cartas (`self.shoe_left`) y las posiciones de cartas, fichas y menús son constantes de píxel en el lienzo de 1280 × 720.
- Las barajas gráficas no tienen cartas de valor 10: el motor usa los valores 1–10 y, cuando sale un 10, `CardSprite.set_identity` dibuja una J, Q o K al azar. Así, en pantalla un 10 siempre se ve como figura.
