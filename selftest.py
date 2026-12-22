"""Offline self-tests for bot.py and bind.py (no network, no keys)."""

import re

import bind
import bot


def main() -> int:
    weights = sum(w for _s, _p, w in bot.BASKET)
    assert abs(weights - 1.0) < 1e-9, weights
    assert len(bot.BASKET) == 12

    rising = [100.0 * (1.001 ** i) for i in range(80)]
    falling = [100.0 * (0.999 ** i) for i in range(80)]
    assert bot.momentum_score(rising) > 0
    assert bot.momentum_score(falling) < 0
    assert bot.momentum_score([100.0] * 10) == 0.0

    assert bot.gross_for_breadth(0.9, 0.01) == 0.95
    assert bot.gross_for_breadth(0.6, 0.0) == 0.75
    assert bot.gross_for_breadth(0.4, -0.02) == 0.55
    assert bot.gross_for_breadth(0.1, -0.02) == 0.35

    weak = {s: -0.02 for s, _p, _w in bot.BASKET}
    plan = bot.plan_orders(100_000.0, weak)
    assert len(plan) == 12, plan
    assert abs(sum(n for _s, n in plan) - 35_000.0) < 1.0, plan

    strong = {s: 0.02 for s, _p, _w in bot.BASKET}
    plan = bot.plan_orders(100_000.0, strong)
    assert len(plan) == 12
    assert abs(sum(n for _s, n in plan) - 95_000.0) < 1.0, plan
    assert max(n for _s, n in plan) <= 100_000.0 * 0.95 * bot.MAX_COIN_WEIGHT + 1

    nonce = bind.bind_nonce("predicted-crypto-race-02", "acct", "agt_x")
    assert re.fullmatch(r"mf1:[a-z2-7]{40}", nonce), nonce
    assert nonce == bind.bind_nonce("predicted-crypto-race-02", "acct", "agt_x")
    print("selftest OK: basket, momentum, gross ladder, plans, bind nonce")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
