# Resultados Experimentales · Bloque B (Fase 7)

- **Réplicas:** 30 semillas independientes
- **Rondas por réplica:** 10000
- **Entrenamiento MC:** 300000 manos por variante (política congelada $\epsilon = 0$ en evaluación)

## 1. Control con reemplazo (`InfiniteShoe`, sin power-ups)

| Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Fichas netas ± IC 95 % | Ruinas / 10k | Latencia (ms/ronda) |
|---|---:|---:|---:|---:|---:|
| MC | -5.673 ± 0.279 | -8.58% ± 0.40% | -7578.0 ± 404.1 | 8.10 | 0.049 |
| PLANNER | -3.098 ± 0.227 | -4.83% ± 0.30% | -3831.3 ± 298.0 | 4.37 | 0.055 |
| BASIC | -3.098 ± 0.227 | -4.83% ± 0.30% | -3831.3 ± 298.0 | 4.37 | 0.041 |

## 2. Evaluación en mesas separadas (Zapato 6 mazos, por variante)

| Variante | Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Capital neto ± IC 95 % | Ruinas | Ronda 1ª ruina | Latencia (ms/ronda) |
|---|---|---:|---:|---:|---:|---:|---:|
| BASE | MC | -4.703 ± 0.253 | -8.50% ± 0.39% | -7588.5 ± 398.1 | 8.13 | 1180 | 0.052 |
| BASE | PLANNER | -2.855 ± 0.238 | -4.90% ± 0.36% | -3953.8 ± 355.5 | 4.57 | 2019 | 0.069 |
| BASE | BASIC | -3.131 ± 0.248 | -4.86% ± 0.34% | -3858.7 ± 341.7 | 4.40 | 2110 | 0.039 |
| PU1 | MC | -7.372 ± 0.220 | -12.78% ± 0.37% | -12210.6 ± 381.4 | 12.83 | 828 | 0.055 |
| PU1 | PLANNER | -2.563 ± 0.264 | -4.53% ± 0.39% | -3576.0 ± 388.9 | 4.20 | 2460 | 0.080 |
| PU1 | BASIC | -3.128 ± 0.226 | -4.81% ± 0.33% | -3813.7 ± 327.0 | 4.43 | 2218 | 0.044 |
| PU2 | MC | -6.091 ± 0.220 | -10.76% ± 0.35% | -9893.3 ± 350.9 | 10.47 | 932 | 0.064 |
| PU2 | PLANNER | -2.520 ± 0.254 | -4.29% ± 0.40% | -3334.0 ± 403.8 | 4.03 | 2349 | 0.080 |
| PU2 | BASIC | -2.917 ± 0.237 | -4.58% ± 0.32% | -3579.3 ± 322.7 | 4.10 | 2310 | 0.043 |
| PU3 | MC | -6.083 ± 0.192 | -10.62% ± 0.28% | -9970.2 ± 295.8 | 10.53 | 959 | 0.055 |
| PU3 | PLANNER | -2.599 ± 0.199 | -4.81% ± 0.34% | -3852.4 ± 338.1 | 4.57 | 2062 | 0.080 |
| PU3 | BASIC | -3.163 ± 0.215 | -4.86% ± 0.30% | -3864.0 ± 304.2 | 4.47 | 2084 | 0.041 |
| ALL | MC | -6.765 ± 0.226 | -11.80% ± 0.35% | -11118.4 ± 367.5 | 11.77 | 903 | 0.069 |
| ALL | PLANNER | -2.383 ± 0.275 | -4.51% ± 0.45% | -3566.7 ± 458.2 | 4.23 | 2296 | 0.113 |
| ALL | BASIC | -2.897 ± 0.275 | -4.53% ± 0.37% | -3528.0 ± 374.7 | 4.07 | 2204 | 0.057 |

## 3. Evaluación en mesa compartida (Duelo MC vs Planificador)

| Variante | Log-Reward MC (x10⁻³) | Log-Reward Planificador (x10⁻³) | ROI MC (%) | ROI Planificador (%) | Supervivencia: Rondas ± IC 95 % | Victorias MC / Planificador / Empate (%) |
|---|---:|---:|---:|---:|---:|---:|
| BASE | -4.789 ± 0.214 | -2.626 ± 0.260 | -8.49% | -4.66% | 1147 ± 135 | 3.3% / 96.7% / 0.0% |
| PU1 | -7.571 ± 0.242 | -2.633 ± 0.215 | -13.23% | -4.63% | 731 ± 72 | 0.0% / 100.0% / 0.0% |
| PU2 | -5.872 ± 0.226 | -2.566 ± 0.208 | -10.52% | -4.57% | 890 ± 90 | 3.3% / 96.7% / 0.0% |
| PU3 | -6.188 ± 0.208 | -2.480 ± 0.223 | -10.78% | -4.77% | 902 ± 108 | 3.3% / 96.7% / 0.0% |
| ALL | -6.672 ± 0.265 | -2.447 ± 0.244 | -11.74% | -4.56% | 810 ± 75 | 3.3% / 96.7% / 0.0% |

## 4. Memoria y costo computacional (Piloto y Huella)

- **Velocidad piloto (mesa compartida con todos los power-ups):** 6551.6 rondas/s
- **Estados en tabla Q de MC:** `{'base': 380, 'pu1': 1821, 'pu2': 1107, 'pu3': 660, 'all': 2532}`
- **Memoria tabla Q de MC (bytes):** `{'base': 334920, 'pu1': 1585012, 'pu2': 1038032, 'pu3': 608032, 'all': 2230028}`
- **Caché del Planificador:** `{'play_hits': 5427356, 'play_misses': 124969, 'play_currsize': 124969, 'dealer_currsize': 6241}` (~15376.2 KB)

## 5. Distribución de apuestas (% de manos, variante ALL)

| Agente | Mín ($10) | 10 % | 25 % | 50 % | All-in |
|---|---:|---:|---:|---:|---:|
| MC | 96.1% | 3.9% | 0.0% | 0.0% | 0.0% |
| PLANNER | 99.8% | 0.2% | 0.0% | 0.0% | 0.0% |
| BASIC | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% |
