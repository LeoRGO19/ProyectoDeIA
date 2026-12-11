import pytest

from blackjack.rules import Action as A, PowerUp as P
from tests.test_table import game


def test_xray_private_and_all_in():
    t = game([10, 8, 9, 7, 8, 10, 2], 2, powers=[P.XRAY])
    for action in [A.BET_ALL_IN, A.BET_MIN, A.BUY_XRAY, A.BUY_NONE]:
        t.step(action)
    assert (t.observation().hole_card, t.observation().next_card) == (10, 2)
    t.step(A.HIT)
    assert t.observation().hand[-1] == 2
    t.step(A.STAND)
    obs = t.observation()
    assert obs.hole_card is obs.next_card is obs.power_up is None
    t.step(A.STAND)
    r = t.history[-1][0]
    assert (r.bet, r.price, r.delta) == (920, 80, -80)


@pytest.mark.parametrize("bust", [False, True])
def test_replace_last_even_after_bust(bust):
    t = game([10, 9, 6, 8, 10, 3] if bust else [10, 9, 6, 8, 9], powers=[P.REPLACE])
    t.step(A.BET_MIN)
    t.step(A.BUY_REPLACE)
    if bust:
        t.step(A.HIT)
        assert set(t.legal_actions()) == {A.STAND, A.USE_REPLACE}
    old = t.observation().hand[-1]
    seen = t.seen[old-1]
    t.step(A.USE_REPLACE)
    assert t.seen[old-1] == seen
    assert t.observation().hand[-1] == (3 if bust else 9)
    assert A.USE_REPLACE not in t.legal_actions()
    t.step(A.STAND)
    assert t.chips == [1050]


@pytest.mark.parametrize("active,win,delta", [(True, False, -120), (False, False, -170), (True, True, 30)])
def test_shield(active, win, delta):
    t = game([10, 10, 9 if win else 6, 8], powers=[P.SHIELD])
    t.step(A.BET_MIN)
    t.step(A.BUY_SHIELD)
    if active:
        t.step(A.USE_SHIELD)
        assert A.USE_SHIELD not in t.legal_actions()
    t.step(A.STAND)
    assert t.history[-1][0].delta == delta


def test_five_complete_rounds_between_purchases():
    t = game([10, 10, 9, 8], powers=[P.SHIELD])
    for remaining in [0, 5, 4, 3, 2, 1, 0]:
        t.step(A.BET_MIN)
        assert t.observation().cooldown == remaining
        assert (A.BUY_SHIELD in t.legal_actions()) == (remaining == 0)
        if t.round == 7:
            break
        t.step(A.BUY_SHIELD if t.round == 1 else A.BUY_NONE)
        while t.phase:
            t.step(A.STAND)
        t.start_round()


def test_unaffordable_and_disabled():
    for powers, chips in [(tuple(P), 10), ((), 1000)]:
        t = game([10, 9, 8, 8], powers=powers)
        t.chips[0] = chips
        t.step(A.BET_ALL_IN)
        assert t.legal_actions() == (A.BUY_NONE,)
        with pytest.raises(ValueError):
            t.step(A.BUY_SHIELD)
        assert t.chips == [chips]
