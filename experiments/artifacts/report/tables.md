# Resultados Experimentales · Bloque B (Fase 7)

- **Réplicas:** 30 semillas independientes
- **Rondas por réplica:** 10000
- **Entrenamiento MC:** 300000 manos por variante (política congelada $\epsilon = 0$ en evaluación)

## 1. Control con reemplazo (`InfiniteShoe`, sin power-ups)

| Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Fichas netas ± IC 95 % | Ruinas / 10k | Latencia (ms/ronda) |
|---|---:|---:|---:|---:|---:|
| MC | -33.230 ± 1.533 | -7.81% ± 0.32% | -80439.2 ± 3312.9 | 85.27 | 0.042 |
| PLANNER | -33.647 ± 2.070 | -4.83% ± 0.30% | -47313.3 ± 2980.3 | 48.73 | 0.038 |
| BASIC | -33.647 ± 2.070 | -4.83% ± 0.30% | -47313.3 ± 2980.3 | 48.73 | 0.028 |

## 2. Evaluación en mesas separadas (Zapato 6 mazos, por variante)

| Variante | Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Capital neto ± IC 95 % | Ruinas | Ronda 1ª ruina | Latencia (ms/ronda) |
|---|---|---:|---:|---:|---:|---:|---:|
| BASE | MC | -33.829 ± 1.351 | -7.58% ± 0.27% | -76589.0 ± 2801.5 | 81.23 | 110 | 0.040 |
| BASE | PLANNER | -33.452 ± 2.403 | -4.86% ± 0.35% | -47636.5 ± 3520.8 | 49.00 | 248 | 0.053 |
| BASE | BASIC | -33.799 ± 2.343 | -4.86% ± 0.34% | -47586.7 ± 3416.6 | 48.93 | 226 | 0.030 |
| PU1 | MC | -25.635 ± 1.007 | -8.43% ± 0.33% | -83293.4 ± 3327.5 | 91.20 | 104 | 0.045 |
| PU1 | PLANNER | -31.427 ± 2.584 | -4.58% ± 0.37% | -44768.6 ± 3705.5 | 46.17 | 315 | 0.062 |
| PU1 | BASIC | -33.344 ± 2.256 | -4.81% ± 0.33% | -47136.7 ± 3270.3 | 48.27 | 258 | 0.031 |
| PU2 | MC | -30.693 ± 1.480 | -8.47% ± 0.38% | -85559.8 ± 3895.3 | 91.87 | 99 | 0.046 |
| PU2 | PLANNER | -29.948 ± 2.496 | -4.33% ± 0.36% | -42288.2 ± 3581.2 | 44.00 | 193 | 0.062 |
| PU2 | BASIC | -31.939 ± 2.194 | -4.58% ± 0.32% | -44793.3 ± 3226.8 | 46.27 | 192 | 0.032 |
| PU3 | MC | -26.627 ± 1.356 | -7.53% ± 0.38% | -76677.9 ± 3960.0 | 82.13 | 124 | 0.043 |
| PU3 | PLANNER | -16.994 ± 1.109 | -4.93% ± 0.32% | -48356.2 ± 3236.2 | 53.03 | 228 | 0.064 |
| PU3 | BASIC | -34.149 ± 2.049 | -4.86% ± 0.30% | -47640.0 ± 3041.9 | 49.50 | 304 | 0.032 |
| ALL | MC | -28.889 ± 1.621 | -8.28% ± 0.45% | -83825.4 ± 4636.5 | 89.37 | 160 | 0.045 |
| ALL | PLANNER | -15.670 ± 1.442 | -4.58% ± 0.42% | -44768.3 ± 4222.5 | 49.03 | 231 | 0.066 |
| ALL | BASIC | -31.643 ± 2.594 | -4.53% ± 0.37% | -44280.0 ± 3746.7 | 45.83 | 275 | 0.035 |

## 3. Evaluación en mesa compartida (Duelo MC vs Planificador)

| Variante | Log-Reward MC (x10⁻³) | Log-Reward Planificador (x10⁻³) | ROI MC (%) | ROI Planificador (%) | Supervivencia: Rondas ± IC 95 % | Victorias MC / Planificador / Empate (%) |
|---|---:|---:|---:|---:|---:|---:|
| BASE | -34.173 ± 1.510 | -32.741 ± 2.096 | -7.78% | -4.76% | 72 ± 17 | 26.7% / 73.3% / 0.0% |
| PU1 | -25.142 ± 1.182 | -32.199 ± 2.696 | -8.25% | -4.65% | 82 ± 21 | 30.0% / 63.3% / 6.7% |
| PU2 | -31.387 ± 1.148 | -32.347 ± 1.908 | -8.77% | -4.70% | 74 ± 22 | 23.3% / 76.7% / 0.0% |
| PU3 | -27.143 ± 1.370 | -15.200 ± 1.175 | -7.71% | -4.52% | 116 ± 81 | 33.3% / 66.7% / 0.0% |
| ALL | -26.407 ± 1.377 | -14.391 ± 1.534 | -7.64% | -4.26% | 82 ± 27 | 36.7% / 63.3% / 0.0% |

## 4. Memoria y costo computacional (Piloto y Huella)

- **Velocidad piloto (mesa compartida con todos los power-ups):** 7517.9 rondas/s
- **Estados en tabla Q de MC:** `{'base': 380, 'pu1': 1855, 'pu2': 1118, 'pu3': 660, 'all': 2557}`
- **Memoria tabla Q de MC (bytes):** `{'base': 341000, 'pu1': 1626468, 'pu2': 1058660, 'pu3': 618304, 'all': 2264808}`
- **Caché del Planificador:** `{'play_hits': 5702540, 'play_misses': 160563, 'play_currsize': 131072, 'dealer_currsize': 6204}` (~16087.0 KB)

## 5. Distribución de apuestas (% de manos, variante ALL)

| Agente | Mín (100) | 10 % | 25 % | 50 % | All-in |
|---|---:|---:|---:|---:|---:|
| MC | 88.0% | 12.0% | 0.0% | 0.0% | 0.0% |
| PLANNER | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| BASIC | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% |
