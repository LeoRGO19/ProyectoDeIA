"""Zapatos reproducibles. peek() nunca consume una carta."""

from random import Random

DECK = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10) * 4


class Shoe:
    def __init__(self, seed=None):
        self.rng = Random(seed)
        self.shuffle()

    def shuffle(self):
        self.cards = list(DECK * 6)
        self.rng.shuffle(self.cards)

    def needs_shuffle(self):
        return len(self.cards) <= 78

    def draw(self):
        return self.cards.pop()

    def peek(self):
        return self.cards[-1]


class InfiniteShoe:
    def __init__(self, seed=None):
        self.rng = Random(seed)
        self.shuffle()

    def shuffle(self):
        self.next_card = self.rng.choice(DECK)

    def needs_shuffle(self):
        return False

    def peek(self):
        return self.next_card

    def draw(self):
        card = self.next_card
        self.next_card = self.rng.choice(DECK)
        return card
