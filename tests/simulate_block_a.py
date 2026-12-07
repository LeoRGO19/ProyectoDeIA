from agents.basic import BasicAgent
from agents.random_agent import RandomAgent
from blackjack.rules import INITIAL_CHIPS, PowerUp
from blackjack.shoe import InfiniteShoe, Shoe
from blackjack.table import Table


def main():
    for shoe_type in (Shoe, InfiniteShoe):
        for powers in ((), tuple(PowerUp)):
            seed = 2026
            table = Table(2, seed=seed, shoe=shoe_type(seed), mode="fixed",
                          horizon=25000, powers=powers)
            agents = [BasicAgent(), RandomAgent(seed + 1)]
            balance = [INITIAL_CHIPS] * 2
            while not table.finished:
                for r in table.play_round(agents):
                    assert r.before == balance[r.seat]
                    balance[r.seat] += r.delta + r.reload
                    assert balance[r.seat] == r.balance == table.chips[r.seat]
                if shoe_type is Shoe:
                    assert sum(table.seen) + len(table.shoe.cards) == 312
            print(shoe_type.__name__, len(powers), table.round, balance)


if __name__ == "__main__":
    main()
