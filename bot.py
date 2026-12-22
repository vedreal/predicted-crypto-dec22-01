"""Steady Tide Crypto: breadth-gated crypto momentum bot for predicted.gg.

Live paper-trading bot for the make.fun predicted-crypto-race-02 bounty.
Runs on the entrant's own machine (stdlib only, no keys committed): reads
hourly closes from Kraken's public OHLC endpoint (predicted.gg serves no
quotes), scores a 12-coin liquid basket on 24h/72h relative momentum, scales
gross exposure by market breadth, and places one tagged market order per
coin on predicted.gg with client_order_id "mf1.<commit8>.<n>".

Scoring is annualized MPPM(gamma=10) over daily splits, which punishes
variance hard: the gross ladder therefore tops out below 1x and drops to a
defensive 0.35x when breadth is weak, so a bad tape costs little while a
broad rally still compounds. Weights tilt toward relative strength but are
capped per coin, keeping single-name jumps from dominating the split.

Env: CT_API_KEY, RACE_COMMIT8 (first 8 hex of the submitted commit),
optional PREDICTED_API_URL / CT_API_URL, DRY_RUN=1 to print the plan only.
"""

from __future__ import annotations

import json
import math
import os
import sys
import urllib.error
import urllib.request

ASSET_CLASS = "crypto"
TIME_IN_FORCE = "gtc"

# (predicted.gg symbol, Kraken pair, base weight)
BASKET = [
    ("BTC-USD", "XBTUSD", 0.22),
    ("ETH-USD", "ETHUSD", 0.16),
    ("SOL-USD", "SOLUSD", 0.10),
    ("XRP-USD", "XRPUSD", 0.08),
    ("ADA-USD", "ADAUSD", 0.06),
    ("DOGE-USD", "DOGEUSD", 0.06),
    ("LINK-USD", "LINKUSD", 0.06),
    ("AVAX-USD", "AVAXUSD", 0.05),
    ("DOT-USD", "DOTUSD", 0.05),
    ("LTC-USD", "LTCUSD", 0.06),
    ("NEAR-USD", "NEARUSD", 0.05),
    ("UNI-USD", "UNIUSD", 0.05),
]

MAX_COIN_WEIGHT = 0.30
MIN_ORDER_USD = 250.0
# Hard cap on gross exposure: with gamma=10 the variance penalty grows
# quadratically, so the ladder never levers past the equity line even on
# the broadest rally, and a liquidation (scored -100) stays out of reach.
MAX_GROSS = 0.95


def http_json(url: str, payload: dict | None = None,
              api_key: str = "", timeout: int = 30) -> dict:
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"Accept": "application/json", "User-Agent": "steady-tide-crypto/1.0"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="GET" if payload is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"HTTP {exc.code} {url}: {exc.read().decode(errors='replace')[:300]}"
        ) from exc


def kraken_closes(pair: str) -> list[float]:
    doc = http_json(
        f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60",
        timeout=20)
    result = doc.get("result") or {}
    keys = [k for k in result if k != "last"]
    if not keys:
        raise RuntimeError(f"no Kraken OHLC for {pair}: {doc.get('error')}")
    return [float(row[4]) for row in result[keys[0]]]


def momentum_score(closes: list[float]) -> float:
    """Blend of 24h and 72h log returns; 0 when history is too short."""
    if len(closes) < 25 or closes[-1] <= 0:
        return 0.0
    r24 = math.log(closes[-1] / closes[-25])
    r72 = math.log(closes[-1] / closes[-73]) if len(closes) >= 73 else r24
    return 0.65 * r24 + 0.35 * r72


def gross_for_breadth(breadth: float, median_score: float) -> float:
    """Exposure ladder: weak breadth or falling median -> defensive book."""
    if breadth >= 0.75 and median_score > 0:
        return 0.95
    if breadth >= 0.55 and median_score > -0.005:
        return 0.75
    if breadth >= 0.35:
        return 0.55
    return 0.35


def plan_orders(equity: float, scores: dict[str, float]) -> list[tuple[str, float]]:
    """Return [(symbol, notional_usd)] for one entry cycle.

    Every basket coin gets an order (the race needs >=10 window fills and
    >=80% tagged orders); notionals tilt by momentum around base weights,
    capped per coin, and scale to the breadth-driven gross target.
    """
    ordered = sorted(scores.values())
    median = ordered[len(ordered) // 2] if ordered else 0.0
    breadth = (sum(1 for s in scores.values() if s > 0) / len(scores)
               if scores else 0.0)
    gross = gross_for_breadth(breadth, median)

    raw: dict[str, float] = {}
    for symbol, _pair, base in BASKET:
        tilt = math.exp(max(-0.6, min(0.6, 8.0 * (scores.get(symbol, 0.0) - median))))
        raw[symbol] = base * tilt
    total = sum(raw.values())
    weights = {s: min(MAX_COIN_WEIGHT, w / total) for s, w in raw.items()}
    wsum = sum(weights.values())
    weights = {s: w / wsum for s, w in weights.items()}

    plan = []
    for symbol, _pair, _base in BASKET:
        notional = equity * gross * weights[symbol]
        if notional >= MIN_ORDER_USD:
            plan.append((symbol, round(notional, 2)))
    return plan


def main() -> int:
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    base_url = (os.environ.get("PREDICTED_API_URL", "").strip()
                or os.environ.get("CT_API_URL", "").strip()
                or "https://api.predicted.gg")
    dry_run = os.environ.get("DRY_RUN", "") == "1"
    if not dry_run and (not api_key or len(commit8) != 8):
        print("CT_API_KEY and RACE_COMMIT8 (8 hex) are required", file=sys.stderr)
        return 2

    scores: dict[str, float] = {}
    for symbol, pair, _base in BASKET:
        scores[symbol] = momentum_score(kraken_closes(pair))
        print(f"{symbol}: score {scores[symbol]:+.4f}")

    equity = 100_000.0
    if not dry_run:
        account = http_json(f"{base_url}/v1/account", api_key=api_key)
        equity = float(account.get("equity") or 0.0)
        if equity <= 0:
            print("account equity unavailable", file=sys.stderr)
            return 1

    plan = plan_orders(equity, scores)
    gross = sum(n for _s, n in plan) / equity if equity else 0.0
    print(f"equity {equity:.2f} gross {gross:.2f} orders {len(plan)}")
    for n, (symbol, notional) in enumerate(plan, start=1):
        client_order_id = f"mf1.{commit8 or 'dryrun00'}.{n}"
        print(f"  {client_order_id} buy {symbol} ${notional:.2f}")
        if dry_run:
            continue
        accepted = http_json(f"{base_url}/v1/orders", payload={
            "client_order_id": client_order_id,
            "symbol": symbol,
            "asset_class": ASSET_CLASS,
            "side": "buy",
            "type": "market",
            "notional": f"{notional:.2f}",
            "time_in_force": TIME_IN_FORCE,
        }, api_key=api_key)
        order = accepted.get("order") or {}
        print(f"    -> status {order.get('status')} filled {order.get('filled_qty')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
