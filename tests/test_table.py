import pytest

from agents.basic import BasicAgent
from blackjack.gym_env import ACTIONS, BlackjackEnv
from blackjack.rules import Action as A, Phase
from blackjack.shoe import Shoe
from blackjack.table import Table


def game(cards, players=1, **options):
    shoe = Shoe(4)
    shoe.cards[-len(cards):] = reversed(cards)
    t = Table(players, shoe=shoe, **options)
    t.start_round()
    return t


def test_s17_and_public_information():
    t = game([10, 9, 1, 8, 7, 6], 2)
    t.step(A.BET_MIN)
    assert t.observation().rival_bet_level == A.BET_MIN
    t.step(A.BET_25)
    t.step(A.BUY_NONE)
    t.step(A.BUY_NONE)
    obs = t.observation()
    assert obs.rival_hand == (9, 7) and obs.hole_card is None and sum(obs.seen) == 5
    t.step(A.STAND)
    t.step(A.STAND)
    assert t.dealer == [1, 6] and t.chips == [1100, 750] and sum(t.seen) == 6
    t.start_round()
    assert t.seat == 1 and t.observation().rival_bet_level is None


def test_dealer_peek_and_natural_push():
    t = game([1, 10, 10, 1])
    t.step(A.BET_ALL_IN)
    t.step(A.BUY_NONE)
    assert t.phase is None and t.chips == [1000]
    assert not any(e.kind == "action" for e in t.events)


@pytest.mark.parametrize("mode", ["fixed", "survival"])
def test_ruin(mode):
    t = game([10, 10, 6, 10, 10], mode=mode, horizon=1)
    t.step(A.BET_ALL_IN)
    t.step(A.BUY_NONE)
    t.step(A.HIT)
    r = t.history[-1][0]
    assert r.ruined and r.after == 0 and r.reward < 0 and t.finished
    assert r.before + r.delta + r.reload == t.chips[0]
    assert r.reload == (1000 if mode == "fixed" else 0)


def test_shuffle_only_between_rounds():
    t = game([10, 9, 9, 8])
    t.shoe.cards = t.shoe.cards[-79:]
    t.step(A.BET_MIN)
    t.step(A.BUY_NONE)
    assert t.shoe.needs_shuffle() and sum(t.seen) == 3
    t.step(A.STAND)
    t.start_round()
    assert sum(t.seen) == 0 and len(t.shoe.cards) == 312


def test_gym_session_matches_table_and_replays():
    env = BlackjackEnv(mode="fixed", horizon=12)
    def run():
        obs, info = env.reset(seed=90)
        balances = []
        while True:
            assert env.observation_space.contains(obs)
            table = env.table
            action = BasicAgent().act(table.observation(), table.legal_actions())
            index = ACTIONS.index(action)
            assert info["action_mask"][index]
            obs, reward, terminated, truncated, info = env.step(index)
            assert not terminated
            if "result" in info:
                assert info["result"].reward == reward
                balances.append(info["result"].after)
            if truncated:
                assert not any(info["action_mask"]) and env.observation_space.contains(obs)
                return balances
    balances = run()
    assert len(balances) == 12 and run() == balances
