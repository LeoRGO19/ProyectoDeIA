from agents.basic import BasicAgent
from blackjack.rules import Action as A
from blackjack.table import Table
from tests.test_table import game


def test_unused_powers_preserve_base_game():
    games = [Table(seed=21, mode="fixed", horizon=150),
             Table(seed=21, mode="fixed", horizon=150, powers=())]
    for _ in range(150):
        assert games[0].play_round([BasicAgent()]) == games[1].play_round([BasicAgent()])
        assert games[0].seen == games[1].seen


def test_replaced_two_card_21_ties_dealer_21():
    t = game([1, 7, 2, 7, 10, 7])
    for action in [A.BET_MIN, A.BUY_REPLACE, A.USE_REPLACE]:
        t.step(action)
    assert t.history[-1][0].outcome == 0 and t.chips == [950]


def test_odd_shield_loss():
    t = game([10, 10, 6, 9])
    t.chips[0] = 1011
    for action in [A.BET_25, A.BUY_SHIELD, A.USE_SHIELD, A.STAND]:
        t.step(action)
    r = t.history[-1][0]
    assert (r.bet, r.price, r.delta, r.after) == (253, 71, -198, 813)


def test_simultaneous_duel_ruin():
    t = game([9, 8, 1, 6, 8, 10], 2)
    for action in [A.BET_ALL_IN, A.BET_ALL_IN, A.BUY_NONE, A.BUY_NONE]:
        t.step(action)
    assert t.finished and t.winner is None and t.chips == [0, 0]
