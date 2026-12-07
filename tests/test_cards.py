from blackjack.cards import cmp, is_bust, is_natural, outcome, score, sum_hand, usable_ace


def test_aces():
    assert usable_ace([1, 1, 9]) and sum_hand([1, 1, 9]) == 21
    assert not usable_ace([1, 1, 10]) and sum_hand([1, 1, 10]) == 12
    assert is_bust([10, 10, 2]) and score([10, 10, 2]) == 0


def test_naturals_and_ties():
    assert is_natural([10, 1]) and not is_natural([7, 7, 7])
    assert outcome([10, 1], [7, 7, 7], True) == 1
    assert outcome([7, 7, 7], [1, 10], False) == -1
    assert outcome([1, 10], [10, 1], True) == cmp(20, 20) == 0
