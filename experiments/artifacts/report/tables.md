# Resultados Experimentales · Bloque B (Fase 7)

- **Réplicas:** 2 semillas independientes
- **Rondas por réplica:** 100
- **Entrenamiento MC:** 500 manos por variante (política congelada $\epsilon = 0$ en evaluación)

## 1. Control con reemplazo (`InfiniteShoe`, sin power-ups)

| Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Fichas netas ± IC 95 % | Ruinas / 10k | Latencia (ms/ronda) |
|---|---:|---:|---:|---:|---:|
| MC | -0.843 ± 0.853 | -8.00% ± 7.84% | 920.0 ± 78.4 | 0.00 | 0.123 |
| PLANNER | +0.714 ± 0.821 | +7.50% ± 8.82% | 1075.0 ± 88.2 | 0.00 | 0.113 |
| BASIC | +0.714 ± 0.821 | +7.50% ± 8.82% | 1075.0 ± 88.2 | 0.00 | 0.082 |

## 2. Evaluación en mesas separadas (Zapato 6 mazos, por variante)

| Variante | Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Capital neto ± IC 95 % | Ruinas | Ronda 1ª ruina | Latencia (ms/ronda) |
|---|---|---:|---:|---:|---:|---:|---:|
| BASE | MC | -34.848 ± 68.302 | -30.99% ± 60.75% | 470.0 ± 1038.8 | 0.50 | 88 | 0.120 |
| BASE | PLANNER | -0.162 ± 0.896 | -1.50% ± 8.82% | 985.0 ± 88.2 | 0.00 | 100 | 0.176 |
| BASE | BASIC | +0.167 ± 1.540 | +2.00% ± 15.68% | 1020.0 ± 156.8 | 0.00 | 100 | 0.115 |
| PU1 | MC | -75.771 ± 15.687 | -33.93% ± 7.98% | -843.5 ± 77.4 | 1.00 | 65 | 0.125 |
| PU1 | PLANNER | -0.696 ± 1.365 | -6.50% ± 12.74% | 935.0 ± 127.4 | 0.00 | 100 | 0.204 |
| PU1 | BASIC | -0.973 ± 1.511 | -9.00% ± 13.72% | 910.0 ± 137.2 | 0.00 | 100 | 0.085 |
| PU2 | MC | -72.663 ± 123.557 | -21.39% ± 15.65% | -170.0 ± 1081.9 | 1.00 | 90 | 0.134 |
| PU2 | PLANNER | +0.279 ± 1.143 | +3.00% ± 11.76% | 1030.0 ± 117.6 | 0.00 | 100 | 0.209 |
| PU2 | BASIC | +0.673 ± 0.550 | +7.00% ± 5.88% | 1070.0 ± 58.8 | 0.00 | 100 | 0.088 |
| PU3 | MC | -5.922 ± 1.098 | -28.32% ± 7.70% | 554.0 ± 60.8 | 0.00 | 100 | 0.127 |
| PU3 | PLANNER | -0.633 ± 1.044 | -6.00% ± 9.80% | 940.0 ± 98.0 | 0.00 | 100 | 0.201 |
| PU3 | BASIC | -0.339 ± 1.620 | -3.00% ± 15.68% | 970.0 ± 156.8 | 0.00 | 100 | 0.095 |
| ALL | MC | -5.205 ± 3.462 | -16.10% ± 26.76% | 603.5 ± 206.8 | 0.00 | 100 | 0.114 |
| ALL | PLANNER | +0.122 ± 1.451 | +1.50% ± 14.70% | 1015.0 ± 147.0 | 0.00 | 100 | 0.227 |
| ALL | BASIC | +0.561 ± 1.296 | +6.00% ± 13.72% | 1060.0 ± 137.2 | 0.00 | 100 | 0.084 |

## 3. Evaluación en mesa compartida (Duelo MC vs Planificador)

| Variante | Log-Reward MC (x10⁻³) | Log-Reward Planificador (x10⁻³) | ROI MC (%) | ROI Planificador (%) | Supervivencia: Rondas ± IC 95 % | Victorias MC / Planificador / Empate (%) |
|---|---:|---:|---:|---:|---:|---:|
| BASE | -1.054 ± 0.218 | +0.388 ± 0.566 | -10.00% | +4.00% | 100 ± 0 | 0.0% / 0.0% / 100.0% |
| PU1 | -45.768 ± 48.148 | -0.728 ± 0.422 | -29.77% | -7.00% | 84 ± 32 | 0.0% / 50.0% / 50.0% |
| PU2 | -123.649 ± 15.475 | -0.302 ± 1.473 | -10.42% | -3.17% | 47 ± 8 | 0.0% / 100.0% / 0.0% |
| PU3 | -17.664 ± 23.327 | -1.458 ± 0.793 | -21.56% | -13.50% | 100 ± 0 | 0.0% / 0.0% / 100.0% |
| ALL | -37.541 ± 65.228 | -1.471 ± 1.248 | -14.56% | -13.50% | 91 ± 18 | 0.0% / 50.0% / 50.0% |

## 4. Memoria y costo computacional (Piloto y Huella)

- **Velocidad piloto (mesa compartida con todos los power-ups):** 2658.0 rondas/s
- **Estados en tabla Q de MC:** `{'base': 280, 'pu1': 308, 'pu2': 318, 'pu3': 315, 'all': 342}`
- **Memoria tabla Q de MC (bytes):** `{'base': 227638, 'pu1': 250148, 'pu2': 257756, 'pu3': 255086, 'all': 293644}`
- **Caché del Planificador:** `{'play_hits': 52172, 'play_misses': 9486, 'play_currsize': 9486, 'dealer_currsize': 751}` (~1199.6 KB)

## 5. Distribución de apuestas (% de manos, variante ALL)

| Agente | Mín ($10) | 10 % | 25 % | 50 % | All-in |
|---|---:|---:|---:|---:|---:|
| MC | 72.5% | 22.5% | 1.5% | 2.5% | 1.0% |
| PLANNER | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| BASIC | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% |
