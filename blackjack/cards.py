"""Evaluación de manos con el as representado por 1."""


def usable_ace(hand):
    return 1 in hand and sum(hand) + 10 <= 21


def sum_hand(hand):
    return sum(hand) + 10 * usable_ace(hand)


def is_bust(hand):
    return sum_hand(hand) > 21


def score(hand):
    total = sum_hand(hand)
    return total if total <= 21 else 0


def is_natural(hand):
    return len(hand) == 2 and 1 in hand and 10 in hand


def cmp(a, b):
    return int(a > b) - int(a < b)


def outcome(hand, dealer, natural):
    if is_bust(hand):
        return -1
    if natural or is_natural(dealer):
        return cmp(natural, is_natural(dealer))
    return cmp(score(hand), score(dealer))
