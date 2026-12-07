"""Estrategia básica multibaraja S17 con las acciones pedir y plantarse."""

from agents.base import Agent
from blackjack.cards import sum_hand, usable_ace
from blackjack.rules import Action, Phase


class BasicAgent(Agent):
    def act(self, observation, legal_actions):
        if observation.phase == Phase.BET:
            return Action.BET_MIN
        if observation.phase == Phase.BUY:
            return Action.BUY_NONE
        hand = observation.hand
        total = sum_hand(hand)
        up = observation.dealer_up
        if usable_ace(hand):
            stand = total >= 19 or (total == 18 and 2 <= up <= 8)
        else:
            stand = (total >= 17 or (13 <= total <= 16 and 2 <= up <= 6)
                     or (total == 12 and 4 <= up <= 6))
        return Action.STAND if stand else Action.HIT
