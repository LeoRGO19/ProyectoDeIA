"""Pruebas de los contratos de la fase 0."""

from pathlib import Path

import pytest

from agents.random_agent import RandomAgent
from blackjack.events import Event, load_log
from blackjack.observation import Observation
from blackjack.rules import Action, MIN_BET, Phase, PowerUp, bet_amount, log_reward, price


def test_prices():
    assert [price(p, 1000) for p in PowerUp] == [80, 50, 70]
    assert price(PowerUp.REPLACE, 10) == 1


def test_bets():
    assert bet_amount(Action.BET_MIN, 1000) == MIN_BET == 100
    assert bet_amount(Action.BET_25, 1000) == 250
    assert bet_amount(Action.BET_ALL_IN, 1000, paid=80) == 920
    assert bet_amount(Action.BET_10, 500) == MIN_BET          # el 10 % (50) queda por debajo del mínimo
    with pytest.raises(ValueError):
        bet_amount(Action.BET_MIN, MIN_BET, paid=1)


def test_reward_is_finite_after_losing_all_in():
    assert log_reward(1000, 1000) == 0
    assert log_reward(1000, 0) < 0


def test_random_agent_picks_legal_action():
    obs = Observation(Phase.PLAY, chips=1000, seen=(0,) * 10, cooldown=0)
    legal = [Action.HIT, Action.STAND]
    assert RandomAgent(seed=1).act(obs, legal) in legal


def test_sample_log_round_trip():
    events = load_log(Path(__file__).parent / "data" / "sample_round.jsonl")
    assert events[0].kind == "round_start"
    assert [Event.from_json(e.to_json()) for e in events] == events
