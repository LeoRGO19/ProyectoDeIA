"""Genera los datos de la presentación a partir de los artefactos de los experimentos.

Escribe en ``presentacion/datos/``:
- ``numeros.tex``: una macro ``\\dato{clave}`` por cada número citado en las diapositivas.
- ``*.dat``: tablas para los gráficos de pgfplots.

Uso (desde la carpeta del proyecto):
    python presentacion/generar_datos.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ART = ROOT / "experiments" / "artifacts"
MODELS = ART / "models"
OUT = Path(__file__).resolve().parent / "datos"

VARIANTS = ("base", "pu1", "pu2", "pu3", "all")
AGENTS = {"mc": "mc", "pl": "planner", "ba": "basic"}
POWERUPS = {"pu1": "X-Ray", "pu2": "Swap", "pu3": "Shield"}


def fmt(x: float, nd: int = 1) -> str:
    """Número con coma decimal y signo menos tipográfico."""
    s = f"{x:,.{nd}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return s.replace("-", "−")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = json.loads((ART / "report" / "summary_metrics.json").read_text(encoding="utf-8"))
    datos: dict[str, str] = {}

    def metricas(prefix: str, m: dict) -> None:
        datos[f"{prefix}-roi"] = fmt(100 * m["roi_mean"], 2)
        datos[f"{prefix}-roi-ci"] = fmt(100 * m["roi_ci95"], 2)
        datos[f"{prefix}-lr"] = fmt(1000 * m["log_reward_mean"], 1)
        datos[f"{prefix}-lr-ci"] = fmt(1000 * m["log_reward_ci95"], 1)
        datos[f"{prefix}-ruinas"] = fmt(m["ruins_mean"], 0)
        datos[f"{prefix}-ruina1"] = fmt(m["first_ruin_round_mean"], 0)
        datos[f"{prefix}-ms"] = fmt(m["ms_per_round_mean"], 3)
        bet = m.get("bet_distribution_pct", {})
        buy = m.get("buy_distribution_pct", {})
        datos[f"{prefix}-apuesta-mayor"] = fmt(100 - bet.get("bet_min", 100.0), 1)
        datos[f"{prefix}-compra"] = fmt(100 - buy.get("none", 100.0), 1)
        # Power-up que más compra (o una raya si no compra nada)
        compras = {k: p for k, p in buy.items() if k != "none" and p >= 0.05}
        datos[f"{prefix}-compra-que"] = POWERUPS[max(compras, key=compras.get)] if compras else "—"

    # Control con zapato infinito
    for k, name in AGENTS.items():
        metricas(f"ctrl-{k}", summary["control"][name])

    # Mesas separadas
    for v in VARIANTS:
        for k, name in AGENTS.items():
            metricas(f"sep-{v}-{k}", summary["separate"][v][name])

    # Promedios entre variantes y rangos de ruinas
    for k, name in AGENTS.items():
        sep = [summary["separate"][v][name] for v in VARIANTS]
        datos[f"sep-{k}-roi-prom"] = fmt(100 * sum(m["roi_mean"] for m in sep) / len(sep), 1)
        datos[f"sep-{k}-ruinas-min"] = fmt(min(m["ruins_mean"] for m in sep), 0)
        datos[f"sep-{k}-ruinas-max"] = fmt(max(m["ruins_mean"] for m in sep), 0)

    # Peso de un duelo: cada réplica es un duelo
    config = json.loads((ART / "evaluation_results.json").read_text(encoding="utf-8"))["config"]
    datos["replicas"] = fmt(config["replicas"], 0)
    datos["duelo-uno"] = fmt(100 / config["replicas"], 1)

    # Mesa compartida
    for v in VARIANTS:
        sh = summary["shared"][v]
        win = sh["survival_win_pct"]
        datos[f"duelo-{v}-mc"] = fmt(win["mc"], 1)
        datos[f"duelo-{v}-pl"] = fmt(win["planner"], 1)
        datos[f"duelo-{v}-empate"] = fmt(win["tie"], 1)
        datos[f"duelo-{v}-rondas"] = fmt(sh["survival_rounds_mean"], 0)
        datos[f"duelo-{v}-rondas-ci"] = fmt(sh["survival_rounds_ci95"], 0)

    # Entrenamiento: Monte Carlo y referencia del planificador
    for v in VARIANTS:
        mc = json.loads((MODELS / v / f"training_log_{v}.json").read_text(encoding="utf-8"))
        pl = json.loads((MODELS / v / "training_log_planner.json").read_text(encoding="utf-8"))
        c = mc["learning_curve"]
        datos[f"train-{v}-estados"] = fmt(mc["final_states"], 0)
        datos[f"train-{v}-acuerdo"] = fmt(100 * mc["basic_agreement"], 1)
        datos[f"train-{v}-acuerdo-ini"] = fmt(100 * c[0]["basic_agreement"], 1)
        datos[f"train-{v}-mps"] = fmt(mc["hands_per_second"], 0)
        datos[f"train-{v}-seg"] = fmt(mc["elapsed_seconds"], 0)
        datos[f"train-{v}-lr-ini"] = fmt(1000 * c[0]["mean_log_reward"], 0)
        datos[f"train-{v}-lr-fin"] = fmt(1000 * sum(p["mean_log_reward"] for p in c[-10:]) / 10, 0)
        pc = pl["learning_curve"]
        datos[f"plref-{v}-ms"] = fmt(pl["mean_decision_ms"], 3)
        datos[f"plref-{v}-mps"] = fmt(pl["hands_per_second"], 0)
        datos[f"plref-{v}-seg"] = fmt(pl["elapsed_seconds"], 0)
        datos[f"plref-{v}-cache"] = fmt(pc[-1]["cache_entries"], 0)
        datos[f"plref-{v}-lr"] = fmt(1000 * sum(p["mean_log_reward"] for p in pc) / len(pc), 0)

        with open(OUT / f"reward_{v}.dat", "w", encoding="utf-8") as f:
            f.write("k mc pl\n")
            for a, b in zip(c, pc):
                f.write(f"{a['hands'] / 1000:g} {1000 * a['mean_log_reward']:.3f} {1000 * b['mean_log_reward']:.3f}\n")

    acuerdos = [
        100 * json.loads((MODELS / v / f"training_log_{v}.json").read_text(encoding="utf-8"))["basic_agreement"]
        for v in VARIANTS
    ]
    datos["train-acuerdo-min"] = fmt(min(acuerdos), 0)
    datos["train-acuerdo-max"] = fmt(max(acuerdos), 0)

    # Curvas de acuerdo de Monte Carlo
    curves = {
        v: json.loads((MODELS / v / f"training_log_{v}.json").read_text(encoding="utf-8"))["learning_curve"]
        for v in VARIANTS
    }
    with open(OUT / "acuerdo.dat", "w", encoding="utf-8") as f:
        f.write("k " + " ".join(VARIANTS) + "\n")
        for i, pt in enumerate(curves["base"]):
            vals = " ".join(f"{100 * curves[v][i]['basic_agreement']:.2f}" for v in VARIANTS)
            f.write(f"{pt['hands'] / 1000:g} {vals}\n")

    # Barras por variante
    def barras(nombre: str, key: str, ci: str, scale: float) -> None:
        with open(OUT / nombre, "w", encoding="utf-8") as f:
            f.write("variante mc mcci pl plci ba baci\n")
            for v in VARIANTS:
                row = [v.upper()]
                for name in AGENTS.values():
                    m = summary["separate"][v][name]
                    row += [f"{scale * m[key]:.3f}", f"{scale * m[ci]:.3f}"]
                f.write(" ".join(row) + "\n")

    barras("retorno.dat", "roi_mean", "roi_ci95", 100)
    barras("logreward.dat", "log_reward_mean", "log_reward_ci95", 1000)

    with open(OUT / "duelo.dat", "w", encoding="utf-8") as f:
        f.write("variante mc pl empate\n")
        for v in VARIANTS:
            w = summary["shared"][v]["survival_win_pct"]
            f.write(f"{v.upper()} {w['mc']:.2f} {w['planner']:.2f} {w['tie']:.2f}\n")

    with open(OUT / "comportamiento.dat", "w", encoding="utf-8") as f:
        f.write("variante mcap plap mccomp plcomp\n")
        for v in VARIANTS:
            s = summary["separate"][v]
            ap = [100 - s[a]["bet_distribution_pct"].get("bet_min", 100.0) for a in ("mc", "planner")]
            co = [100 - s[a]["buy_distribution_pct"].get("none", 100.0) for a in ("mc", "planner")]
            f.write(f"{v.upper()} {ap[0]:.3f} {ap[1]:.3f} {co[0]:.3f} {co[1]:.3f}\n")

    ejemplos(datos)

    with open(OUT / "numeros.tex", "w", encoding="utf-8") as f:
        f.write("% Generado por presentacion/generar_datos.py. No editar a mano.\n")
        for k, val in sorted(datos.items()):
            f.write(f"\\expandafter\\def\\csname dato@{k}\\endcsname{{{val}}}\n")
    print(f"{len(datos)} números y {len(list(OUT.glob('*.dat')))} tablas en {OUT}")


def ejemplos(datos: dict[str, str]) -> None:
    """Ejemplos calculados con el propio planificador (zapato infinito, sin cartas vistas)."""
    from agents.planner import (
        INFINITE_PROBS, PlannerAgent, _expectimax_play, add_card_to_state,
        dealer_distribution, stand_outcome_probs,
    )
    from blackjack.rules import Action, PowerUp, bet_amount, price

    probs = INFINITE_PROBS

    # Árbol expectimax: 16 duro contra un 7 del crupier
    total, up = 16, 7
    dd = dealer_distribution(up, None, probs)
    w, _, l = stand_outcome_probs(total, False, dd)
    datos["ex-plantarse"] = fmt(w - l, 3)
    datos["ex-pedir"] = fmt(_expectimax_play(total, False, False, dd, probs, False, False, 1.0)[0], 3)
    p_bust = 0.0
    for card in range(1, 11):
        nt, ns = add_card_to_state(total, False, card)
        if nt > 21:
            p_bust += probs[card - 1]
        else:
            datos[f"ex-carta{card}"] = fmt(_expectimax_play(nt, ns, False, dd, probs, False, False, 1.0)[0], 3)
    datos["ex-p-carta"] = fmt(100 * probs[0], 1)
    datos["ex-p-pasa"] = fmt(100 * p_bust, 1)

    # Kelly: utilidad esperada de cada apuesta y de comprar Shield
    pw, pp, pl = PlannerAgent._quick_round_distribution(probs)
    datos["kelly-pw"] = fmt(100 * pw, 1)
    datos["kelly-pp"] = fmt(100 * pp, 1)
    datos["kelly-pl"] = fmt(100 * pl, 1)
    niveles = {"min": Action.BET_MIN, "25": Action.BET_25, "50": Action.BET_50, "allin": Action.BET_ALL_IN}
    for key, level in niveles.items():
        stake = bet_amount(level, 1000, 0)
        datos[f"kelly-1000-{key}-fichas"] = fmt(stake, 0)
        datos[f"kelly-1000-{key}"] = fmt(1000 * PlannerAgent._kelly_expected_utility(1000, stake, 0, pw, pp, pl), 1)
    for chips in (1000, 250):
        stake = bet_amount(Action.BET_MIN, chips, 0)
        costo = price(PowerUp.SHIELD, chips)
        datos[f"kelly-{chips}-shield-costo"] = fmt(costo, 0)
        datos[f"kelly-{chips}-sin"] = fmt(1000 * PlannerAgent._kelly_expected_utility(chips, stake, 0, pw, pp, pl), 1)
        datos[f"kelly-{chips}-con"] = fmt(
            1000 * PlannerAgent._kelly_expected_utility(chips, stake, costo, pw, pp, pl, shield=True), 1)


if __name__ == "__main__":
    main()
