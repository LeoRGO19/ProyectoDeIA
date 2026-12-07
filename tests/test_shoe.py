from collections import Counter

from blackjack.shoe import DECK, InfiniteShoe, Shoe


def test_cut_and_conservation():
    shoe = Shoe(123)
    dealt = []
    for _ in range(234):
        assert not shoe.needs_shuffle()
        dealt.append(shoe.draw())
    assert shoe.needs_shuffle()
    assert Counter(dealt + shoe.cards) == Counter(DECK * 6)
    shoe.shuffle()
    assert not shoe.needs_shuffle() and len(shoe.cards) == 312


def test_peeking_does_not_change_replay():
    for kind in (Shoe, InfiniteShoe):
        a, b = kind(428), kind(428)
        for _ in range(312):
            assert a.peek() == a.peek() == b.draw() == a.draw()
