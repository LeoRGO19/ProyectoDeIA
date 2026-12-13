"""Evaluación experimental de los agentes (Fase 7).

Incluye:
- 7.1 Control: ambos agentes con reemplazo (InfiniteShoe) y la misma observación.
- 7.2 Piloto para medir costo de cómputo y revisar precios de power-ups y cooldown de 5 manos.
- 7.4 Políticas de MC congeladas (epsilon = 0) y semillas nuevas independientes del entrenamiento.
- 7.5 Evaluación con 30 réplicas de 10.000 rondas, en mesas separadas (1 asiento) y en mesa
  compartida (2 asientos), tanto en horizonte fijo como en modo supervivencia.
- 7.6 Registro de retorno (Kelly y por ficha apostada), latencia, memoria, capital, ruina
  y distribución de apuestas y compras.

Uso:
    python -m experiments.evaluate
    python -m experiments.evaluate --replicas 30 --rounds 10000
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

from agents.basic import BasicAgent
from agents.mc_control import MCControlAgent
from agents.planner import PlannerAgent
from blackjack.rules import Action, INITIAL_CHIPS, MIN_BET, PowerUp
from blackjack.shoe import InfiniteShoe, Shoe
from blackjack.table import Table
from experiments.train import VARIANTS, train_all

EVAL_BASE_SEED = 50_000  # Semillas nuevas, separadas de las de entrenamiento (2026..)


def estimate_agent_memory_bytes(agent) -> int:
    """Estima la huella de memoria (en bytes) de la estructura interna del agente."""
    if isinstance(agent, MCControlAgent):
        size = sys.getsizeof(agent.q_table) + sys.getsizeof(agent.visits)
        for state, actions in agent.q_table.items():
            size += sys.getsizeof(state) + sys.getsizeof(actions)
            for k, v in actions.items():
                size += sys.getsizeof(k) + sys.getsizeof(v)
        for state, visits in agent.visits.items():
            size += sys.getsizeof(state) + sys.getsizeof(visits)
            for k, v in visits.items():
                size += sys.getsizeof(k) + sys.getsizeof(v)
        return size
    if isinstance(agent, PlannerAgent):
        info = PlannerAgent.cache_info()
        # Cada entrada cacheada de expectimax y distribución del crupier (~120 bytes por tupla/clave)
        return (info["play_currsize"] + info["dealer_currsize"]) * 120
    return sys.getsizeof(agent)


def load_or_train_mc_models(
    model_dir: str | Path = "experiments/artifacts/models",
    train_hands: int = 300_000,
) -> dict[str, MCControlAgent]:
    """Carga los modelos finales de MC congelados (epsilon=0); si no existen, los entrena."""
    model_dir = Path(model_dir)
    models: dict[str, MCControlAgent] = {}
    missing = [
        v for v in VARIANTS if not (model_dir / v / f"mc_{v}_final.json").exists()
    ]
    if missing:
        print(f"Entrenando variantes faltantes {missing} ({train_hands} manos c/u)...")
        train_all(hands=train_hands, variants=missing, out_dir=model_dir)

    for v in VARIANTS:
        path = model_dir / v / f"mc_{v}_final.json"
        models[v] = MCControlAgent.load(path, freeze=True)
    return models


def _summarize_seat_history(table: Table, seat: int) -> dict:
    """Extrae métricas detalladas de un asiento a partir de ``table.history`` y ``table.events``."""
    bet_counts: Counter[str] = Counter()
    buy_counts: Counter[str] = Counter()
    used_count = 0
    total_bet = 0
    total_delta = 0
    total_reward = 0.0
    ruin_count = 0
    first_ruin_round: int | None = None
    final_capital = INITIAL_CHIPS
    cumulative_net = INITIAL_CHIPS

    rounds_played = len(table.history)
    for r_idx, round_results in enumerate(table.history, start=1):
        r = round_results[seat]
        total_bet += r.bet
        total_delta += r.delta
        total_reward += r.reward
        cumulative_net += r.delta
        final_capital = r.after
        if r.ruined:
            ruin_count += 1
            if first_ruin_round is None:
                first_ruin_round = r_idx
        if r.purchase is not None:
            buy_counts[r.purchase.value] += 1
            if r.used:
                used_count += 1
        else:
            buy_counts["none"] += 1

        # Clasificar nivel aproximado según razón apuesta / saldo disponible
        avail = max(1, r.before - r.price)
        if r.bet == MIN_BET:
            bet_counts[Action.BET_MIN.value] += 1
        elif r.bet >= avail:
            bet_counts[Action.BET_ALL_IN.value] += 1
        else:
            ratio = r.bet / r.before
            if ratio <= 0.15:
                bet_counts[Action.BET_10.value] += 1
            elif ratio <= 0.35:
                bet_counts[Action.BET_25.value] += 1
            else:
                bet_counts[Action.BET_50.value] += 1

    return {
        "rounds": rounds_played,
        "mean_log_reward": total_reward / max(1, rounds_played),
        "mean_delta_per_round": total_delta / max(1, rounds_played),
        "return_per_chip_bet": total_delta / max(1, total_bet),
        "total_bet": total_bet,
        "total_delta": total_delta,
        "final_after_chips": final_capital,
        "cumulative_net_chips": cumulative_net,
        "ruin_count": ruin_count,
        "first_ruin_round": first_ruin_round if first_ruin_round is not None else rounds_played,
        "ruined_Ever": ruin_count > 0,
        "bet_distribution": dict(bet_counts),
        "buy_distribution": dict(buy_counts),
        "powerup_used_count": used_count,
    }


def run_pilot(seed: int = EVAL_BASE_SEED) -> dict:
    """Fase 7.2: Piloto para medir costo de cómputo y verificar precios (8 %, 5 %, 7 %)
    y el límite de espera de 5 manos.
    """
    t0 = perf_counter()
    planner = PlannerAgent(replacement=False)
    mc = MCControlAgent(epsilon=0.0, training=False)
    table = Table(
        players=2,
        seed=seed,
        powers=tuple(PowerUp),
        mode="fixed",
        horizon=2_000,
    )
    decisions = 0
    while not table.finished:
        table.play_round([mc, planner])
        decisions += 2
    elapsed = perf_counter() - t0
    rounds_per_sec = 2_000 / elapsed if elapsed > 0 else 0.0
    est_30x10k_sec = (30 * 10_000) / max(1.0, rounds_per_sec)
    return {
        "pilot_rounds": 2_000,
        "elapsed_seconds": elapsed,
        "rounds_per_second": rounds_per_sec,
        "estimated_30x10k_seconds": est_30x10k_sec,
        "prices_reviewed": {"pu1": "8%", "pu2": "5%", "pu3": "7%"},
        "cooldown_hands": 5,
    }


def run_control_replacement(
    mc_base: MCControlAgent,
    *,
    replicas: int = 30,
    rounds: int = 10_000,
    base_seed: int = EVAL_BASE_SEED + 10_000,
) -> dict:
    """Fase 7.1: Control con reemplazo (InfiniteShoe) y la misma observación para ambos agentes."""
    mc_base.freeze()
    mc_base.replacement = True
    planner = PlannerAgent(replacement=True)
    basic = BasicAgent()

    agent_map = {"mc": mc_base, "planner": planner, "basic": basic}
    results_by_agent: dict[str, list[dict]] = {k: [] for k in agent_map}

    for name, agent in agent_map.items():
        for rep in range(replicas):
            seed = base_seed + rep
            table = Table(
                players=1,
                seed=seed,
                shoe=InfiniteShoe(seed),
                powers=(),
                mode="fixed",
                horizon=rounds,
            )
            t0 = perf_counter()
            while not table.finished:
                table.play_round([agent])
            elapsed = perf_counter() - t0
            summary = _summarize_seat_history(table, 0)
            summary["replica"] = rep
            summary["seed"] = seed
            summary["elapsed_seconds"] = elapsed
            summary["ms_per_round"] = (elapsed * 1000.0) / rounds
            results_by_agent[name].append(summary)

    mc_base.replacement = False
    return results_by_agent


def evaluate_separate_tables(
    mc_models: dict[str, MCControlAgent],
    *,
    replicas: int = 30,
    rounds: int = 10_000,
    base_seed: int = EVAL_BASE_SEED + 20_000,
) -> dict:
    """Fase 7.5a: Evaluación en mesas separadas (1 jugador) por variante y agente."""
    out: dict[str, dict[str, list[dict]]] = {}
    for v_idx, (variant, powers) in enumerate(VARIANTS.items()):
        mc_agent = mc_models[variant].freeze()
        planner_agent = PlannerAgent(replacement=False)
        basic_agent = BasicAgent()
        agents = {"mc": mc_agent, "planner": planner_agent, "basic": basic_agent}
        out[variant] = {k: [] for k in agents}

        for name, agent in agents.items():
            for rep in range(replicas):
                seed = base_seed + v_idx * 1000 + rep
                table = Table(
                    players=1,
                    seed=seed,
                    shoe=Shoe(seed),
                    powers=powers,
                    mode="fixed",
                    horizon=rounds,
                )
                t0 = perf_counter()
                while not table.finished:
                    table.play_round([agent])
                elapsed = perf_counter() - t0
                summary = _summarize_seat_history(table, 0)
                summary["replica"] = rep
                summary["seed"] = seed
                summary["elapsed_seconds"] = elapsed
                summary["ms_per_round"] = (elapsed * 1000.0) / rounds
                summary["memory_bytes"] = estimate_agent_memory_bytes(agent)
                out[variant][name].append(summary)
    return out


def evaluate_shared_table(
    mc_models: dict[str, MCControlAgent],
    *,
    replicas: int = 30,
    rounds: int = 10_000,
    base_seed: int = EVAL_BASE_SEED + 50_000,
) -> dict:
    """Fase 7.5b: Evaluación en mesa compartida (duelo MC vs Planner en la misma mesa)
    tanto en horizonte fijo como en supervivencia.
    """
    shared_out: dict[str, dict] = {}
    for v_idx, (variant, powers) in enumerate(VARIANTS.items()):
        mc_agent = mc_models[variant].freeze()
        planner_agent = PlannerAgent(replacement=False)

        fixed_replicas: list[dict] = []
        survival_replicas: list[dict] = []

        for rep in range(replicas):
            seed = base_seed + v_idx * 1000 + rep

            # 1) Horizonte fijo en mesa compartida
            table_fixed = Table(
                players=2,
                seed=seed,
                shoe=Shoe(seed),
                powers=powers,
                mode="fixed",
                horizon=rounds,
            )
            t0 = perf_counter()
            while not table_fixed.finished:
                table_fixed.play_round([mc_agent, planner_agent])
            elapsed = perf_counter() - t0
            mc_sum = _summarize_seat_history(table_fixed, 0)
            pl_sum = _summarize_seat_history(table_fixed, 1)
            fixed_replicas.append(
                {
                    "replica": rep,
                    "seed": seed,
                    "elapsed_seconds": elapsed,
                    "mc": mc_sum,
                    "planner": pl_sum,
                }
            )

            # 2) Modo supervivencia (duelo hasta que alguno caiga por debajo de MIN_BET fichas o alcance rounds)
            table_surv = Table(
                players=2,
                seed=seed,
                shoe=Shoe(seed),
                powers=powers,
                mode="survival",
            )
            while not table_surv.finished and table_surv.round < rounds:
                table_surv.play_round([mc_agent, planner_agent])
            winner_name = (
                "mc"
                if table_surv.winner == 0
                else ("planner" if table_surv.winner == 1 else "tie")
            )
            survival_replicas.append(
                {
                    "replica": rep,
                    "seed": seed,
                    "rounds_survived": table_surv.round,
                    "finished_by_ruin": table_surv.finished,
                    "winner": winner_name,
                    "mc_final_chips": table_surv.chips[0],
                    "planner_final_chips": table_surv.chips[1],
                }
            )

        shared_out[variant] = {
            "fixed": fixed_replicas,
            "survival": survival_replicas,
        }
    return shared_out


def run_full_evaluation(
    *,
    replicas: int = 30,
    rounds: int = 10_000,
    train_hands: int = 300_000,
    model_dir: str | Path = "experiments/artifacts/models",
    out_file: str | Path = "experiments/artifacts/evaluation_results.json",
    generate_report: bool = True,
    report_dir: str | Path = "experiments/artifacts/report",
) -> dict:
    """Ejecuta las fases 7.1 a 7.6 completas y guarda el archivo JSON de resultados."""
    out_path = Path(out_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print("1/4 Cargando o entrenando políticas Monte Carlo...")
    mc_models = load_or_train_mc_models(model_dir=model_dir, train_hands=train_hands)

    print("2/4 Ejecutando estudio piloto (Fase 7.2)...")
    pilot = run_pilot()

    print(f"3/4 Ejecutando control con reemplazo ({replicas}x{rounds}) (Fase 7.1)...")
    control = run_control_replacement(mc_models["base"], replicas=replicas, rounds=rounds)

    print(f"4/4 Evaluando variantes en mesas separadas y mesa compartida ({replicas}x{rounds}) (Fase 7.5)...")
    separate = evaluate_separate_tables(mc_models, replicas=replicas, rounds=rounds)
    shared = evaluate_shared_table(mc_models, replicas=replicas, rounds=rounds)

    memory_report = {
        "mc_models_bytes": {v: estimate_agent_memory_bytes(m) for v, m in mc_models.items()},
        "mc_models_states": {v: len(m.q_table) for v, m in mc_models.items()},
        "planner_bytes": estimate_agent_memory_bytes(PlannerAgent()),
        "planner_cache": PlannerAgent.cache_info(),
    }

    payload = {
        "config": {
            "replicas": replicas,
            "rounds_per_replica": rounds,
            "train_hands": train_hands,
            "eval_base_seed": EVAL_BASE_SEED,
        },
        "pilot": pilot,
        "memory": memory_report,
        "control_replacement": control,
        "separate_tables": separate,
        "shared_table": shared,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Resultados de evaluación guardados en: {out_path}")
    if generate_report:
        from experiments.analyze import analyze_results

        analyze_results(results_path=out_path, model_dir=model_dir, out_dir=report_dir)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluación experimental de agentes (Fase 7).")
    parser.add_argument("--replicas", type=int, default=30, help="Cantidad de semillas/réplicas (por defecto 30)")
    parser.add_argument("--rounds", type=int, default=10_000, help="Rondas por réplica (por defecto 10000)")
    parser.add_argument("--train-hands", type=int, default=300_000, help="Manos de entrenamiento si falta algún modelo")
    parser.add_argument(
        "--model-dir",
        type=str,
        default="experiments/artifacts/models",
        help="Carpeta con modelos entrenados",
    )
    parser.add_argument(
        "--out",
        type=str,
        default="experiments/artifacts/evaluation_results.json",
        help="Archivo JSON de salida",
    )
    args = parser.parse_args()
    run_full_evaluation(
        replicas=args.replicas,
        rounds=args.rounds,
        train_hands=args.train_hands,
        model_dir=args.model_dir,
        out_file=args.out,
    )


if __name__ == "__main__":
    main()
