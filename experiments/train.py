"""Entrenamiento del agente First-Visit Monte Carlo Control (Fases 4 y 7.3).

Entrena el agente MC hasta 300.000 manos por variante (base, pu1, pu2, pu3 y all),
guardando puntos intermedios (checkpoints) y la curva de aprendizaje para su análisis.

También genera la curva de referencia del planificador: juega las mismas manos de
entrenamiento, con la misma semilla, para comparar las dos curvas. El planificador no aprende.

Uso:
    python -m experiments.train
    python -m experiments.train --hands 300000 --seed 2026
    python -m experiments.train --planner-reference      # solo la curva del planificador
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from time import perf_counter

from agents.mc_control import MCControlAgent
from agents.planner import PlannerAgent
from blackjack.rules import PowerUp
from blackjack.shoe import InfiniteShoe, Shoe
from blackjack.table import Table

VARIANTS: dict[str, tuple[PowerUp, ...]] = {
    "base": (),
    "pu1": (PowerUp.XRAY,),
    "pu2": (PowerUp.REPLACE,),
    "pu3": (PowerUp.SHIELD,),
    "all": (PowerUp.XRAY, PowerUp.REPLACE, PowerUp.SHIELD),
}

DEFAULT_CHECKPOINTS = (10_000, 25_000, 50_000, 100_000, 150_000, 200_000, 250_000, 300_000)


def train_variant(
    variant: str,
    *,
    hands: int = 300_000,
    seed: int = 2026,
    replacement: bool = False,
    checkpoints: tuple[int, ...] = DEFAULT_CHECKPOINTS,
    out_dir: str | Path = "experiments/artifacts/models",
) -> dict:
    """Entrena una variante de Monte Carlo y guarda políticas en los checkpoints y al final."""
    powers = VARIANTS[variant]
    out_path = Path(out_dir) / variant
    out_path.mkdir(parents=True, exist_ok=True)

    # Decaimiento calibrado para que epsilon pase de 0.35 a ~0.01 hacia el final del entrenamiento
    decay = (0.01 / 0.35) ** (1.0 / max(1, hands))
    agent = MCControlAgent(
        epsilon=0.35,
        epsilon_min=0.01,
        epsilon_decay=decay,
        seed=seed,
        training=True,
        replacement=replacement,
    )

    shoe_cls = InfiniteShoe if replacement else Shoe
    table = Table(
        players=1,
        seed=seed,
        shoe=shoe_cls(seed),
        powers=powers,
        mode="fixed",
        horizon=hands,
    )

    checkpoint_set = {c for c in checkpoints if c <= hands}
    learning_curve: list[dict] = []
    window_rewards: list[float] = []
    window_deltas: list[int] = []
    t0 = perf_counter()

    for step in range(1, hands + 1):
        res = table.play_round([agent])[0]
        window_rewards.append(res.reward)
        window_deltas.append(res.delta)

        if step % 5_000 == 0 or step in checkpoint_set or step == hands:
            mean_rew = sum(window_rewards) / len(window_rewards)
            mean_delta = sum(window_deltas) / len(window_deltas)
            agreement = agent.basic_strategy_agreement()
            learning_curve.append(
                {
                    "hands": step,
                    "mean_log_reward": mean_rew,
                    "mean_delta": mean_delta,
                    "basic_agreement": agreement,
                    "states": len(agent.q_table),
                    "epsilon": agent.epsilon,
                }
            )
            window_rewards.clear()
            window_deltas.clear()

        if step in checkpoint_set:
            agent.save(out_path / f"mc_{variant}_{step}.json")

    elapsed = perf_counter() - t0
    final_file = out_path / f"mc_{variant}_final.json"
    agent.save(final_file)

    summary = {
        "variant": variant,
        "powers": [p.value for p in powers],
        "hands": hands,
        "seed": seed,
        "replacement": replacement,
        "elapsed_seconds": elapsed,
        "hands_per_second": hands / elapsed if elapsed > 0 else 0.0,
        "final_states": len(agent.q_table),
        "basic_agreement": agent.basic_strategy_agreement(),
        "final_model": str(final_file),
        "learning_curve": learning_curve,
    }
    with open(out_path / f"training_log_{variant}.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def planner_reference_variant(
    variant: str,
    *,
    hands: int = 300_000,
    seed: int = 2026,
    window: int = 5_000,
    out_dir: str | Path = "experiments/artifacts/models",
) -> dict:
    """Juega ``hands`` manos con el planificador en la mesa de entrenamiento de ``variant``.

    Usa la misma semilla que ``train_variant`` y registra las mismas ventanas que la curva de
    aprendizaje de Monte Carlo, para dibujar las dos juntas. Las cartas coinciden mientras las
    decisiones coinciden; después cada agente sigue su propia partida con el mismo zapato inicial.
    """
    powers = VARIANTS[variant]
    out_path = Path(out_dir) / variant
    out_path.mkdir(parents=True, exist_ok=True)

    agent = PlannerAgent(replacement=False)
    table = Table(players=1, seed=seed, shoe=Shoe(seed), powers=powers, mode="fixed", horizon=hands)

    curve: list[dict] = []
    window_rewards: list[float] = []
    window_deltas: list[int] = []
    decisions_before = 0
    t0 = perf_counter()

    for step in range(1, hands + 1):
        res = table.play_round([agent])[0]
        window_rewards.append(res.reward)
        window_deltas.append(res.delta)

        if step % window == 0 or step == hands:
            times = agent.decision_times[decisions_before:]
            decisions_before = len(agent.decision_times)
            cache = PlannerAgent.cache_info()
            curve.append(
                {
                    "hands": step,
                    "mean_log_reward": sum(window_rewards) / len(window_rewards),
                    "mean_delta": sum(window_deltas) / len(window_deltas),
                    "mean_decision_ms": 1000.0 * sum(times) / len(times) if times else 0.0,
                    "cache_entries": cache["play_currsize"] + cache["dealer_currsize"],
                }
            )
            window_rewards.clear()
            window_deltas.clear()

    elapsed = perf_counter() - t0
    summary = {
        "variant": variant,
        "agent": "planner",
        "powers": [p.value for p in powers],
        "hands": hands,
        "seed": seed,
        "elapsed_seconds": elapsed,
        "hands_per_second": hands / elapsed if elapsed > 0 else 0.0,
        "mean_decision_ms": 1000.0 * sum(agent.decision_times) / max(1, len(agent.decision_times)),
        "cache": PlannerAgent.cache_info(),
        "learning_curve": curve,
    }
    with open(out_path / "training_log_planner.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def planner_reference_all(
    *,
    hands: int = 300_000,
    seed: int = 2026,
    variants: Sequence[str] = ("base", "pu1", "pu2", "pu3", "all"),
    out_dir: str | Path = "experiments/artifacts/models",
) -> dict[str, dict]:
    """Curva de referencia del planificador para cada variante, con las semillas de ``train_all``."""
    results: dict[str, dict] = {}
    for idx, variant in enumerate(variants):  # misma semilla que train_all para cada posición
        summary = planner_reference_variant(variant, hands=hands, seed=seed + idx * 100, out_dir=out_dir)
        results[variant] = summary
        print(
            f"[Planner {variant}] {hands} manos en {summary['elapsed_seconds']:.2f}s "
            f"({summary['hands_per_second']:.0f} manos/s) | {summary['mean_decision_ms']:.3f} ms/decisión"
        )
    return results


def train_all(
    *,
    hands: int = 300_000,
    seed: int = 2026,
    variants: Sequence[str] = ("base", "pu1", "pu2", "pu3", "all"),
    out_dir: str | Path = "experiments/artifacts/models",
) -> dict[str, dict]:
    results: dict[str, dict] = {}
    for idx, variant in enumerate(variants):
        summary = train_variant(
            variant,
            hands=hands,
            seed=seed + idx * 100,
            out_dir=out_dir,
        )
        results[variant] = summary
        print(
            f"[Train {variant}] {hands} manos en {summary['elapsed_seconds']:.2f}s "
            f"({summary['hands_per_second']:.0f} manos/s) | "
            f" estados={summary['final_states']} | acuerdo básica={summary['basic_agreement']*100:.1f}%"
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Entrenar agente Monte Carlo Control.")
    parser.add_argument("--hands", type=int, default=300_000, help="Manos por variante (por defecto 300000)")
    parser.add_argument("--seed", type=int, default=2026, help="Semilla base")
    parser.add_argument(
        "--variants",
        nargs="+",
        default=["base", "pu1", "pu2", "pu3", "all"],
        choices=list(VARIANTS.keys()),
        help="Variantes a entrenar",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default="experiments/artifacts/models",
        help="Directorio de salida para modelos y curvas",
    )
    parser.add_argument(
        "--planner-reference",
        action="store_true",
        help="Solo genera la curva de referencia del planificador (training_log_planner.json)",
    )
    args = parser.parse_args()
    if not args.planner_reference:
        train_all(hands=args.hands, seed=args.seed, variants=args.variants, out_dir=args.out_dir)
    planner_reference_all(hands=args.hands, seed=args.seed, variants=args.variants, out_dir=args.out_dir)


if __name__ == "__main__":
    main()
