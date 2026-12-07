"""Compra y efectos de las ventajas de una mano."""

from blackjack.rules import Action, MIN_BET, PowerUp, bet_amount, price

PURCHASES = {
    Action.BUY_XRAY: PowerUp.XRAY,
    Action.BUY_REPLACE: PowerUp.REPLACE,
    Action.BUY_SHIELD: PowerUp.SHIELD,
}


def can_buy(power, chips, level):
    stake = MIN_BET if level == Action.BET_ALL_IN else bet_amount(level, chips)
    return chips - price(power, chips) >= stake


def xray(shoe, dealer):
    return dealer[1], shoe.peek()


def replace_last(hand, shoe):
    old = hand[-1]
    hand[-1] = shoe.draw()
    return old, hand[-1]


def loss(stake, shield):
    return (stake + 1) // 2 if shield else stake
