# predicted-crypto-dec22-01

[![make.fun · predicted-crypto-race-02](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![rank](https://make.fun/badge/predicted-crypto-race-02/vedreal/predicted-crypto-dec22-01/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![reward](https://make.fun/badge/predicted-crypto-race-02/vedreal/predicted-crypto-dec22-01/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)

Steady Tide Crypto: a breadth-gated crypto momentum paper-trading bot for
the make.fun predicted-crypto-race-02 bounty on predicted.gg.

## How it trades

- A 12-coin liquid basket (BTC, ETH, SOL, XRP, ADA, DOGE, LINK, AVAX, DOT,
  LTC, NEAR, UNI) bought with one tagged market order per coin
  (`client_order_id` = `mf1.<commit8>.<n>`), clearing the activity and
  repo-to-tape tagging gates alongside the single `mf1:` bind order.
- Each coin is scored on a blend of 24h and 72h log returns from Kraken's
  public hourly OHLC (predicted.gg serves no quotes). Order notionals tilt
  toward relative strength around fixed base weights, capped per coin.
- Gross exposure follows market breadth: 0.95x of equity on a broad rally,
  0.75x neutral-positive, 0.55x mixed, and a defensive 0.35x when breadth
  collapses, so a falling tape costs little.
- Scoring is annualized MPPM(gamma=10) over daily splits; the steep variance
  penalty is why the book stays below 1x gross and diversified instead of
  concentrating in one leveraged name.

## Files

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to `/output`.
- `bot.py` — the live strategy (stdlib only, runs on the entrant's machine).
- `bind.py` — bind-by-receipt helper that writes `PREDICTED.json`.
- `PREDICTED.json` — handle, resting bind order, and signed receipt.
- `selftest.py` — offline checks of momentum, the gross ladder, planning,
  and the bind nonce.

Paper trading only. No API keys are committed; the bot reads `CT_API_KEY`
and `RACE_COMMIT8` from the environment.
