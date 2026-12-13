"""Análisis estadístico, generación de tablas y gráficos (Fase 7.6).

Un solo comando (`python -m experiments.analyze`) regenera las tablas en Markdown/CSV
y las figuras PNG a partir de los resultados de entrenamiento y evaluación (y si no existen,
los genera automáticamente).

Métricas cubiertas (7.6):
- Retorno medio por mano (Kelly log-reward y fichas netas) con IC del 95 % entre réplicas.
- Retorno por ficha apostada.
- Curva de aprendizaje de Monte Carlo Control (acuerdo con estrategia básica y retorno).
- Latencia (ms/ronda), memoria (KB y estados/caché), capital neto y tasa/tiempo de ruina.
- Distribución de niveles de apuesta y uso de power-ups.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from blackjack.rules import MIN_BET, Action
from experiments.train import VARIANTS


def mean_and_ci95(values: list[float]) -> tuple[float, float]:
    """Media e intervalo de confianza del 95 % (t-Student aproximado / normal para n=30)."""
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    mean = sum(values) / n
    if n < 2:
        return mean, 0.0
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    se = math.sqrt(var / n)
    # Valor crítico t_{0.975, df=29} = 2.045 (o 1.96 para n grande)
    t_crit = 2.045 if n == 30 else 1.96
    return mean, t_crit * se


def _aggregate_replicas(replicas: list[dict]) -> dict:
    log_rewards = [r["mean_log_reward"] for r in replicas]
    deltas = [r["mean_delta_per_round"] for r in replicas]
    rois = [r["return_per_chip_bet"] for r in replicas]
    nets = [r["cumulative_net_chips"] for r in replicas]
    ruins = [r["ruin_count"] for r in replicas]
    first_ruins = [r["first_ruin_round"] for r in replicas]
    latencies = [r.get("ms_per_round", 0.0) for r in replicas]

    bet_totals: Counter[str] = Counter()
    buy_totals: Counter[str] = Counter()
    for r in replicas:
        bet_totals.update(r.get("bet_distribution", {}))
        buy_totals.update(r.get("buy_distribution", {}))

    total_bets_count = max(1, sum(bet_totals.values()))
    bet_pct = {k: (v * 100.0) / total_bets_count for k, v in bet_totals.items()}

    total_buys_count = max(1, sum(buy_totals.values()))
    buy_pct = {k: (v * 100.0) / total_buys_count for k, v in buy_totals.items()}

    lr_m, lr_ci = mean_and_ci95(log_rewards)
    d_m, d_ci = mean_and_ci95(deltas)
    roi_m, roi_ci = mean_and_ci95(rois)
    net_m, net_ci = mean_and_ci95(nets)
    ruin_m, ruin_ci = mean_and_ci95(ruins)
    fruin_m, _ = mean_and_ci95(first_ruins)
    lat_m, lat_ci = mean_and_ci95(latencies)

    return {
        "log_reward_mean": lr_m,
        "log_reward_ci95": lr_ci,
        "delta_mean": d_m,
        "delta_ci95": d_ci,
        "roi_mean": roi_m,
        "roi_ci95": roi_ci,
        "net_chips_mean": net_m,
        "net_chips_ci95": net_ci,
        "ruins_mean": ruin_m,
        "ruins_ci95": ruin_ci,
        "first_ruin_round_mean": fruin_m,
        "ms_per_round_mean": lat_m,
        "ms_per_round_ci95": lat_ci,
        "bet_distribution_pct": bet_pct,
        "buy_distribution_pct": buy_pct,
    }


def _plot_learning_curves(model_dir: Path, figures_dir: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    found = False
    for variant in VARIANTS:
        log_file = model_dir / variant / f"training_log_{variant}.json"
        if not log_file.exists():
            continue
        with open(log_file, encoding="utf-8") as f:
            data = json.load(f)
        curve = data.get("learning_curve", [])
        if not curve:
            continue
        found = True
        xs = [pt["hands"] / 1000.0 for pt in curve]
        agreements = [pt["basic_agreement"] * 100.0 for pt in curve]
        rewards = [pt["mean_log_reward"] * 1000.0 for pt in curve]
        axes[0].plot(xs, agreements, marker="o", markersize=3, label=variant.upper())
        axes[1].plot(xs, rewards, marker="o", markersize=3, label=variant.upper())

    if not found:
        plt.close(fig)
        return

    axes[0].set_title("Acuerdo con Estrategia Básica S17 (%)")
    axes[0].set_xlabel("Manos de entrenamiento (miles)")
    axes[0].set_ylabel("Acuerdo (%)")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend()

    axes[1].set_title("Retorno medio de Kelly durante entrenamiento (x10⁻³)")
    axes[1].set_xlabel("Manos de entrenamiento (miles)")
    axes[1].set_ylabel("Log-reward medio (x10⁻³)")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(figures_dir / "learning_curves.png", dpi=150)
    plt.close(fig)


def _plot_training_comparison(model_dir: Path, figures_dir: Path) -> None:
    """Log-reward por ventana de 5.000 manos: Monte Carlo aprendiendo frente al planificador."""
    variants = [
        v for v in VARIANTS
        if (model_dir / v / f"training_log_{v}.json").exists()
        and (model_dir / v / "training_log_planner.json").exists()
    ]
    if not variants:
        return
    fig, axes = plt.subplots(1, len(variants), figsize=(3.2 * len(variants), 3.6), sharey=True, squeeze=False)
    for ax, variant in zip(axes[0], variants):
        for name, label in ((f"training_log_{variant}.json", "Monte Carlo"), ("training_log_planner.json", "Planificador")):
            with open(model_dir / variant / name, encoding="utf-8") as f:
                curve = json.load(f).get("learning_curve", [])
            ax.plot([pt["hands"] / 1000.0 for pt in curve], [pt["mean_log_reward"] * 1000.0 for pt in curve], label=label)
        ax.set_title(variant.upper())
        ax.set_xlabel("Manos (miles)")
        ax.grid(True, alpha=0.3)
    axes[0][0].set_ylabel("Log-reward medio (x10⁻³)")
    axes[0][0].legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "training_comparison.png", dpi=150)
    plt.close(fig)


def _plot_variant_returns(summary_sep: dict, figures_dir: Path) -> None:
    variants = list(summary_sep.keys())
    agents = ["mc", "planner", "basic"]
    labels = {"mc": "Monte Carlo", "planner": "Planificador", "basic": "Básico"}
    colors = {"mc": "#2b6cb0", "planner": "#2f855a", "basic": "#718096"}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    width = 0.25
    x = list(range(len(variants)))

    for idx, ag in enumerate(agents):
        offset = (idx - 1) * width
        xs = [pos + offset for pos in x]
        roi_means = [summary_sep[v][ag]["roi_mean"] * 100.0 for v in variants]
        roi_cis = [summary_sep[v][ag]["roi_ci95"] * 100.0 for v in variants]
        axes[0].bar(
            xs,
            roi_means,
            width=width,
            yerr=roi_cis,
            capsize=3,
            label=labels[ag],
            color=colors[ag],
        )

        lr_means = [summary_sep[v][ag]["log_reward_mean"] * 1000.0 for v in variants]
        lr_cis = [summary_sep[v][ag]["log_reward_ci95"] * 1000.0 for v in variants]
        axes[1].bar(
            xs,
            lr_means,
            width=width,
            yerr=lr_cis,
            capsize=3,
            label=labels[ag],
            color=colors[ag],
        )

    axes[0].set_xticks(x)
    axes[0].set_xticklabels([v.upper() for v in variants])
    axes[0].axhline(0, color="black", linewidth=0.8)
    axes[0].set_title("Retorno por ficha apostada (%) ± IC 95 %")
    axes[0].set_ylabel("Retorno / Apuesta (%)")
    axes[0].grid(True, axis="y", alpha=0.3)
    axes[0].legend()

    axes[1].set_xticks(x)
    axes[1].set_xticklabels([v.upper() for v in variants])
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set_title("Crecimiento logarítmico (Kelly x10⁻³) ± IC 95 %")
    axes[1].set_ylabel("Log-reward por mano (x10⁻³)")
    axes[1].grid(True, axis="y", alpha=0.3)
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(figures_dir / "returns_by_variant.png", dpi=150)
    plt.close(fig)


def _plot_bet_distributions(summary_sep: dict, figures_dir: Path) -> None:
    bet_levels = [
        Action.BET_MIN.value,
        Action.BET_10.value,
        Action.BET_25.value,
        Action.BET_50.value,
        Action.BET_ALL_IN.value,
    ]
    variant = "all" if "all" in summary_sep else next(iter(summary_sep))
    agents = ["mc", "planner", "basic"]
    labels = {"mc": "Monte Carlo", "planner": "Planificador", "basic": "Básico"}

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    width = 0.25
    x = list(range(len(bet_levels)))

    for idx, ag in enumerate(agents):
        dist = summary_sep[variant][ag]["bet_distribution_pct"]
        vals = [dist.get(b, 0.0) for b in bet_levels]
        xs = [pos + (idx - 1) * width for pos in x]
        ax.bar(xs, vals, width=width, label=labels[ag])

    ax.set_xticks(x)
    ax.set_xticklabels([f"Mín ({MIN_BET})", "10 %", "25 %", "50 %", "All-in"])
    ax.set_ylabel("Frecuencia (%)")
    ax.set_title(f"Distribución de apuestas por agente (variante {variant.upper()})")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "bet_distribution.png", dpi=150)
    plt.close(fig)


def _plot_shared_duel(shared_summary: dict, figures_dir: Path) -> None:
    variants = list(shared_summary.keys())
    x = list(range(len(variants)))
    width = 0.25

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    mc_wins = [shared_summary[v]["survival_win_pct"]["mc"] for v in variants]
    pl_wins = [shared_summary[v]["survival_win_pct"]["planner"] for v in variants]
    ties = [shared_summary[v]["survival_win_pct"]["tie"] for v in variants]

    ax.bar([p - width for p in x], mc_wins, width=width, label="Gana Monte Carlo", color="#2b6cb0")
    ax.bar(x, pl_wins, width=width, label="Gana Planificador", color="#2f855a")
    ax.bar([p + width for p in x], ties, width=width, label="Empate / Ambos sobreviven", color="#a0aec0")

    ax.set_xticks(x)
    ax.set_xticklabels([v.upper() for v in variants])
    ax.set_ylabel("Porcentaje de réplicas (%)")
    ax.set_title("Resultado del duelo en mesa compartida (Modo Supervivencia)")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures_dir / "shared_table_duel.png", dpi=150)
    plt.close(fig)


def analyze_results(
    *,
    results_path: str | Path = "experiments/artifacts/evaluation_results.json",
    model_dir: str | Path = "experiments/artifacts/models",
    out_dir: str | Path = "experiments/artifacts/report",
) -> dict:
    """Procesa los resultados de evaluación y genera tablas Markdown y gráficos PNG."""
    results_path = Path(results_path)
    model_dir = Path(model_dir)
    out_dir = Path(out_dir)
    figures_dir = out_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    if not results_path.exists():
        from experiments.evaluate import run_full_evaluation

        run_full_evaluation(
            model_dir=model_dir,
            out_file=results_path,
            generate_report=False,
        )

    with open(results_path, encoding="utf-8") as f:
        raw = json.load(f)

    # 1. Control con reemplazo
    control_summary = {
        ag: _aggregate_replicas(reps)
        for ag, reps in raw["control_replacement"].items()
    }

    # 2. Mesas separadas por variante
    separate_summary: dict[str, dict[str, dict]] = {}
    for variant, by_agent in raw["separate_tables"].items():
        separate_summary[variant] = {
            ag: _aggregate_replicas(reps) for ag, reps in by_agent.items()
        }

    # 3. Mesa compartida
    shared_summary: dict[str, dict] = {}
    for variant, modes in raw["shared_table"].items():
        mc_fixed = _aggregate_replicas([r["mc"] for r in modes["fixed"]])
        pl_fixed = _aggregate_replicas([r["planner"] for r in modes["fixed"]])
        surv_reps = modes["survival"]
        n_surv = max(1, len(surv_reps))
        win_counts = Counter(r["winner"] for r in surv_reps)
        rounds_surv = [r["rounds_survived"] for r in surv_reps]
        rs_m, rs_ci = mean_and_ci95(rounds_surv)
        shared_summary[variant] = {
            "fixed_mc": mc_fixed,
            "fixed_planner": pl_fixed,
            "survival_rounds_mean": rs_m,
            "survival_rounds_ci95": rs_ci,
            "survival_win_pct": {
                "mc": (win_counts.get("mc", 0) * 100.0) / n_surv,
                "planner": (win_counts.get("planner", 0) * 100.0) / n_surv,
                "tie": (win_counts.get("tie", 0) * 100.0) / n_surv,
            },
        }

    # 4. Generar gráficos
    _plot_learning_curves(model_dir, figures_dir)
    _plot_training_comparison(model_dir, figures_dir)
    _plot_variant_returns(separate_summary, figures_dir)
    _plot_bet_distributions(separate_summary, figures_dir)
    _plot_shared_duel(shared_summary, figures_dir)

    # 5. Generar tablas en Markdown
    md_lines = [
        "# Resultados Experimentales · Bloque B (Fase 7)",
        "",
        f"- **Réplicas:** {raw['config']['replicas']} semillas independientes",
        f"- **Rondas por réplica:** {raw['config']['rounds_per_replica']}",
        f"- **Entrenamiento MC:** {raw['config']['train_hands']} manos por variante (política congelada $\\epsilon = 0$ en evaluación)",
        "",
        "## 1. Control con reemplazo (`InfiniteShoe`, sin power-ups)",
        "",
        "| Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Fichas netas ± IC 95 % | Ruinas / 10k | Latencia (ms/ronda) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for ag, st in control_summary.items():
        md_lines.append(
            f"| {ag.upper()} | {st['log_reward_mean']*1000:+.3f} ± {st['log_reward_ci95']*1000:.3f} | "
            f"{st['roi_mean']*100:+.2f}% ± {st['roi_ci95']*100:.2f}% | "
            f"{st['net_chips_mean']:.1f} ± {st['net_chips_ci95']:.1f} | "
            f"{st['ruins_mean']:.2f} | {st['ms_per_round_mean']:.3f} |"
        )

    md_lines.extend(
        [
            "",
            "## 2. Evaluación en mesas separadas (Zapato 6 mazos, por variante)",
            "",
            "| Variante | Agente | Log-Reward (x10⁻³) ± IC 95 % | Retorno/Apuesta (%) ± IC 95 % | Capital neto ± IC 95 % | Ruinas | Ronda 1ª ruina | Latencia (ms/ronda) |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for variant, by_ag in separate_summary.items():
        for ag, st in by_ag.items():
            md_lines.append(
                f"| {variant.upper()} | {ag.upper()} | "
                f"{st['log_reward_mean']*1000:+.3f} ± {st['log_reward_ci95']*1000:.3f} | "
                f"{st['roi_mean']*100:+.2f}% ± {st['roi_ci95']*100:.2f}% | "
                f"{st['net_chips_mean']:.1f} ± {st['net_chips_ci95']:.1f} | "
                f"{st['ruins_mean']:.2f} | {st['first_ruin_round_mean']:.0f} | "
                f"{st['ms_per_round_mean']:.3f} |"
            )

    md_lines.extend(
        [
            "",
            "## 3. Evaluación en mesa compartida (Duelo MC vs Planificador)",
            "",
            "| Variante | Log-Reward MC (x10⁻³) | Log-Reward Planificador (x10⁻³) | ROI MC (%) | ROI Planificador (%) | Supervivencia: Rondas ± IC 95 % | Victorias MC / Planificador / Empate (%) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for variant, sh in shared_summary.items():
        mc_s = sh["fixed_mc"]
        pl_s = sh["fixed_planner"]
        wp = sh["survival_win_pct"]
        md_lines.append(
            f"| {variant.upper()} | "
            f"{mc_s['log_reward_mean']*1000:+.3f} ± {mc_s['log_reward_ci95']*1000:.3f} | "
            f"{pl_s['log_reward_mean']*1000:+.3f} ± {pl_s['log_reward_ci95']*1000:.3f} | "
            f"{mc_s['roi_mean']*100:+.2f}% | {pl_s['roi_mean']*100:+.2f}% | "
            f"{sh['survival_rounds_mean']:.0f} ± {sh['survival_rounds_ci95']:.0f} | "
            f"{wp['mc']:.1f}% / {wp['planner']:.1f}% / {wp['tie']:.1f}% |"
        )

    mem = raw.get("memory", {})
    md_lines.extend(
        [
            "",
            "## 4. Memoria y costo computacional (Piloto y Huella)",
            "",
            f"- **Velocidad piloto (mesa compartida con todos los power-ups):** {raw['pilot']['rounds_per_second']:.1f} rondas/s",
            f"- **Estados en tabla Q de MC:** `{mem.get('mc_models_states', {})}`",
            f"- **Memoria tabla Q de MC (bytes):** `{mem.get('mc_models_bytes', {})}`",
            f"- **Caché del Planificador:** `{mem.get('planner_cache', {})}` (~{mem.get('planner_bytes', 0) / 1024:.1f} KB)",
            "",
            "## 5. Distribución de apuestas (% de manos, variante ALL)",
            "",
            f"| Agente | Mín ({MIN_BET}) | 10 % | 25 % | 50 % | All-in |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    target_v = "all" if "all" in separate_summary else next(iter(separate_summary))
    for ag, st in separate_summary[target_v].items():
        bd = st["bet_distribution_pct"]
        md_lines.append(
            f"| {ag.upper()} | "
            f"{bd.get(Action.BET_MIN.value, 0.0):.1f}% | "
            f"{bd.get(Action.BET_10.value, 0.0):.1f}% | "
            f"{bd.get(Action.BET_25.value, 0.0):.1f}% | "
            f"{bd.get(Action.BET_50.value, 0.0):.1f}% | "
            f"{bd.get(Action.BET_ALL_IN.value, 0.0):.1f}% |"
        )

    report_md_path = out_dir / "tables.md"
    with open(report_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    summary_payload = {
        "control": control_summary,
        "separate": separate_summary,
        "shared": shared_summary,
        "report_markdown": str(report_md_path),
        "figures_dir": str(figures_dir),
    }
    with open(out_dir / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2)

    print(f"Tablas generadas en: {report_md_path}")
    print(f"Gráficos generados en: {figures_dir}")
    return summary_payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Regenera tablas y gráficos del Bloque B con un solo comando."
    )
    parser.add_argument(
        "--results",
        type=str,
        default="experiments/artifacts/evaluation_results.json",
        help="Ruta al archivo JSON de evaluación (se genera si no existe)",
    )
    parser.add_argument(
        "--model-dir",
        type=str,
        default="experiments/artifacts/models",
        help="Directorio de modelos entrenados",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default="experiments/artifacts/report",
        help="Directorio de salida para tablas y figuras",
    )
    args = parser.parse_args()
    analyze_results(
        results_path=args.results,
        model_dir=args.model_dir,
        out_dir=args.out_dir,
    )


if __name__ == "__main__":
    main()
