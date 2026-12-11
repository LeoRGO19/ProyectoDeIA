"""Pruebas del Bloque B: Agente Monte Carlo (Fase 4), Planificador (Fase 5) y Evaluación (Fase 7)."""

from pathlib import Path

import pytest

from agents.basic import BasicAgent
from agents.mc_control import MCControlAgent, card_group, chips_tier, true_count_bin
from agents.planner import INFINITE_PROBS, PlannerAgent, dealer_distribution, unseen_probs
from blackjack.observation import Observation
from blackjack.rules import Action as A, INITIAL_CHIPS, Phase, PowerUp as P, log_reward
from blackjack.shoe import InfiniteShoe, Shoe
from blackjack.table import Table
from experiments.analyze import analyze_results, mean_and_ci95
from experiments.evaluate import run_full_evaluation
from experiments.train import train_variant


def test_mc_state_abstractions_and_count():
    # Zapato sin cartas vistas -> conteo 0
    assert true_count_bin((0,) * 10) == 0
    # Muchas cartas bajas vistas (2..6) -> conteo positivo alto (+2)
    assert true_count_bin((0, 15, 15, 15, 15, 15, 0, 0, 0, 0)) == 2
    # Muchas cartas altas vistas (As y 10) -> conteo negativo (-2)
    assert true_count_bin((20, 0, 0, 0, 0, 0, 0, 0, 0, 60)) == -2

    assert chips_tier(100) == 0
    assert chips_tier(500) == 1
    assert chips_tier(1000) == 2
    assert chips_tier(2000) == 3

    assert [card_group(c) for c in (None, 1, 4, 8, 10)] == [0, 1, 2, 3, 4]


def test_mc_first_visit_update_and_save_load(tmp_path: Path):
    agent = MCControlAgent(epsilon=0.0, alpha=0.5, gamma=1.0, seed=1, training=True)
    obs_bet = Observation(phase=Phase.BET, chips=1000, seen=(0,) * 10, cooldown=0)
    obs_play = Observation(
        phase=Phase.PLAY,
        chips=1000,
        seen=(0,) * 10,
        cooldown=0,
        bet_level=A.BET_MIN,
        hand=(10, 6),
        dealer_up=10,
    )

    a_bet = agent.act(obs_bet, (A.BET_MIN, A.BET_10))
    a_play1 = agent.act(obs_play, (A.STAND, A.HIT))
    # Repetir el mismo par (estado, acción) en la misma mano para verificar First-Visit
    a_play2 = agent.act(obs_play, (A.STAND, A.HIT))
    assert a_play1 == a_play2

    reward = log_reward(1000, 1010)
    agent.end_round(reward)

    st_play = agent.encode_state(obs_play)
    # First-Visit: el conteo de visitas debe ser 1 aunque se visitó dos veces en el episodio
    assert agent.visits[st_play][a_play1.value] == 1
    assert pytest.approx(agent.q_table[st_play][a_play1.value]) == 0.5 * reward

    model_file = tmp_path / "mc_policy.json"
    agent.save(model_file)
    loaded = MCControlAgent.load(model_file, freeze=True)
    assert not loaded.training and loaded.epsilon == 0.0
    assert loaded.episodes_trained == 1
    assert pytest.approx(loaded.q_table[st_play][a_play1.value]) == agent.q_table[st_play][a_play1.value]
    assert loaded.act(obs_bet, (A.BET_MIN, A.BET_10)) == a_bet


def test_mc_validates_on_gymnasium_blackjack_v1():
    agent = MCControlAgent(epsilon=0.25, epsilon_min=0.01, epsilon_decay=0.9998, seed=7)
    info = agent.train_on_gym_v1(episodes=15_000, seed=7)
    assert info["episodes"] == 15_000
    assert info["states"] >= 150
    # Tras 15.000 manos en Blackjack-v1, la política se acerca significativamente a la estrategia básica
    assert agent.basic_strategy_agreement() >= 0.72


def test_planner_with_replacement_reproduces_optimal_basic_strategy():
    planner = PlannerAgent(replacement=True)
    basic = BasicAgent()
    matches = 0
    total = 0
    for soft in (False, True):
        for hand_sum in range(13 if soft else 12, 21):
            for up in range(1, 11):
                hand = (1, hand_sum - 11) if soft else (10, hand_sum - 10)
                obs = Observation(
                    phase=Phase.PLAY,
                    chips=1000,
                    seen=(0,) * 10,
                    cooldown=0,
                    bet_level=A.BET_MIN,
                    hand=hand,
                    dealer_up=up,
                )
                pa = planner.act(obs, (A.STAND, A.HIT))
                ba = basic.act(obs, (A.STAND, A.HIT))
                matches += int(pa == ba)
                total += 1
    assert matches == total == 170
    assert planner.last_decision_seconds >= 0.0
    assert len(planner.decision_times) == 170


def test_planner_powerups_and_kelly_betting():
    planner = PlannerAgent(replacement=False)

    # 1. Con PU1 (Rayos X): si la próxima carta nos da 21 exacto (tenemos 11 y next_card=10), pide carta
    obs_xray_hit = Observation(
        phase=Phase.PLAY,
        chips=1000,
        seen=(0,) * 10,
        cooldown=5,
        bet_level=A.BET_25,
        hand=(5, 6),
        dealer_up=10,
        power_up=P.XRAY,
        power_up_used=True,
        hole_card=10,
        next_card=10,
    )
    assert planner.act(obs_xray_hit, (A.STAND, A.HIT)) == A.HIT

    # Con PU1 (Rayos X): si tenemos 15 contra 20 del crupier pero next_card=10 nos hace pasarnos, se planta
    obs_xray_stand = Observation(
        phase=Phase.PLAY,
        chips=1000,
        seen=(0,) * 10,
        cooldown=5,
        bet_level=A.BET_25,
        hand=(10, 5),
        dealer_up=10,
        power_up=P.XRAY,
        power_up_used=True,
        hole_card=10,
        next_card=10,
    )
    assert planner.act(obs_xray_stand, (A.STAND, A.HIT)) == A.STAND

    # 2. Con PU2 (Reemplazo): si la mano se pasó de 21 (ej. 10+6+10=26), el planificador usa USE_REPLACE
    obs_bust_replace = Observation(
        phase=Phase.PLAY,
        chips=1000,
        seen=(0,) * 10,
        cooldown=5,
        bet_level=A.BET_MIN,
        hand=(10, 6, 10),
        dealer_up=10,
        power_up=P.REPLACE,
        power_up_used=False,
    )
    assert planner.act(obs_bust_replace, (A.STAND, A.USE_REPLACE)) == A.USE_REPLACE

    # 3. Con PU3 (Escudo): mano mala (16 contra 10) con escudo disponible -> activa USE_SHIELD
    obs_shield = Observation(
        phase=Phase.PLAY,
        chips=1000,
        seen=(0,) * 10,
        cooldown=5,
        bet_level=A.BET_50,
        hand=(10, 6),
        dealer_up=10,
        power_up=P.SHIELD,
        power_up_used=False,
    )
    assert planner.act(obs_shield, (A.STAND, A.HIT, A.USE_SHIELD)) == A.USE_SHIELD

    # 4. Kelly betting: con zapato neutro apuesta el mínimo; con zapato muy favorable (muchas bajas vistas) sube apuesta
    obs_bet_neutral = Observation(phase=Phase.BET, chips=1000, seen=(0,) * 10, cooldown=0)
    assert planner.act(obs_bet_neutral, (A.BET_MIN, A.BET_10, A.BET_25, A.BET_50, A.BET_ALL_IN)) == A.BET_MIN

    obs_bet_rich = Observation(
        phase=Phase.BET,
        chips=1000,
        seen=(0, 24, 24, 24, 24, 24, 15, 10, 0, 0),
        cooldown=0,
    )
    bet_rich = planner.act(obs_bet_rich, (A.BET_MIN, A.BET_10, A.BET_25, A.BET_50, A.BET_ALL_IN))
    assert bet_rich in (A.BET_10, A.BET_25, A.BET_50)

    # 5. Compra de power-ups: con apuesta grande (50 %) compra ventaja para proteger/mejorar EV
    obs_buy_high_stake = Observation(
        phase=Phase.BUY,
        chips=1000,
        seen=(0,) * 10,
        cooldown=0,
        bet_level=A.BET_50,
    )
    buy_act = planner.act(obs_buy_high_stake, (A.BUY_NONE, A.BUY_XRAY, A.BUY_REPLACE, A.BUY_SHIELD))
    assert buy_act in (A.BUY_XRAY, A.BUY_REPLACE, A.BUY_SHIELD)


def test_end_to_end_pipeline_train_evaluate_and_analyze(tmp_path: Path):
    model_dir = tmp_path / "models"
    results_file = tmp_path / "eval.json"
    report_dir = tmp_path / "report"

    # Entrenar miniatura de las variantes
    for v in ("base", "pu1", "pu2", "pu3", "all"):
        summary = train_variant(v, hands=500, seed=100, checkpoints=(250, 500), out_dir=model_dir)
        assert Path(summary["final_model"]).exists()

    # Evaluar y analizar con un solo flujo
    eval_data = run_full_evaluation(
        replicas=2,
        rounds=100,
        train_hands=500,
        model_dir=model_dir,
        out_file=results_file,
        generate_report=True,
        report_dir=report_dir,
    )
    assert results_file.exists()
    assert "control_replacement" in eval_data
    assert "separate_tables" in eval_data
    assert "shared_table" in eval_data

    summary_report = analyze_results(
        results_path=results_file,
        model_dir=model_dir,
        out_dir=report_dir,
    )
    assert Path(summary_report["report_markdown"]).exists()
    assert (report_dir / "figures" / "learning_curves.png").exists()
    assert (report_dir / "figures" / "returns_by_variant.png").exists()
    assert (report_dir / "figures" / "bet_distribution.png").exists()
    assert (report_dir / "figures" / "shared_table_duel.png").exists()
