#!/usr/bin/env python3
"""
redteam.py - plug in your own attack on Zen's peg and score it.

An attack is a class with two methods, called every simulated day:

  payments(view) -> list of {"side": "coin" | "ord", "x": log_price, "capital": coins,
                             "group": name}
      Called once per chain per day. view["chain"] is 0 = Jen, 1 = Ken, 2 = Yen.
      "coin": a fake coin-priced payment at log price x (in coins; the honest middle is
              view["honest_coin_mid"], about log 2). Lower x pushes S UP.
      "ord":  a fake ordinary payment at log value x (base units relative to truth;
              honest middle is view["honest_ord_mid"]). Higher x pushes S UP.
      "capital": the attacker's money behind it, in coins. The rules let it count at
              most capital/30 a day (coin-days), times the group's influence.
      "group": a set of receiving accounts. Its influence drops 20% a day while its
              prices are more than 3% from the honest middle, and recovers 5% a day.
              Groups start at full influence (as if prepared in advance).

  markets(view) -> list of (log_offset, volume_coins)
      Called once per day for each market pair: view["pair"] is (0,1) Jen-Ken,
      (0,2) Jen-Yen or (1,2) Ken-Yen. Places orders at a wrong coin ratio; others fill
      them, so the attacker loses about volume x |offset| each day.

  The view also gives every chain's published S ("S") and own-payment S ("own_S"),
  in log error units only through the truth ("truth", "true_ratio"): the attacker is
  assumed to see everything public and to know the real metal prices.

Score (per chain): largest error of S, longest run of days above 5% and above 10%,
and costs in DAYS of one chain's coin-priced value (capital held, fees, market losses).

Run the built-in examples:  python3 redteam.py
Write your own: copy an example class, then  python3 redteam.py --only MyAttack
Needs numpy and robust_sim.py next to it.
"""

import argparse
import math

import numpy as np

import robust_sim as rs

LOG3 = math.log(1.03)


# ---------------------------------------------------------------- examples

class JenPayments:
    """Fake coin-priced payments on Jen only."""
    def __init__(self, capital_days=120, offset=0.2):
        self.cd, self.off = capital_days, offset

    def payments(self, v):
        if v["chain"] != 0 or not in_attack(v["day"]):
            return []
        return [{"side": "coin", "x": v["centre_coin"] - self.off,
                 "capital": self.cd * v["day_value_coins"], "group": "jen"}]

    def markets(self, v):
        return []


class CommonMode:
    """The same push on ALL THREE chains' payments at once. The markets stay honest,
    so the ratios between the coins stay right and the cross-check sees nothing."""
    def __init__(self, capital_days=120, offset=0.2):
        self.cd, self.off = capital_days, offset

    def payments(self, v):
        if not in_attack(v["day"]):
            return []
        return [{"side": "coin", "x": v["centre_coin"] - self.off,
                 "capital": self.cd * v["day_value_coins"], "group": f"c{v['chain']}"}]

    def markets(self, v):
        return []


class CommonModeStealth:
    """Common-mode push that stays just inside the 3% influence tolerance."""
    def __init__(self, capital_days=120):
        self.cd = capital_days

    def payments(self, v):
        if not in_attack(v["day"]):
            return []
        return [{"side": "coin", "x": v["honest_coin_mid"] - 0.029,
                 "capital": self.cd * v["day_value_coins"], "group": f"s{v['chain']}"}]

    def markets(self, v):
        return []


class JenPlusBothMarkets:
    """Fake payments on Jen plus wrong ratios on both of Jen's markets."""
    def __init__(self, capital_days=120, loss_days=12, offset=0.2):
        self.cd, self.ld, self.off = capital_days, loss_days, offset

    def payments(self, v):
        if v["chain"] != 0 or not in_attack(v["day"]):
            return []
        return [{"side": "coin", "x": v["centre_coin"] - self.off,
                 "capital": self.cd * v["day_value_coins"], "group": "jen"}]

    def markets(self, v):
        if not in_attack(v["day"]) or v["pair"][0] != 0:
            return []
        per_day = self.ld * v["day_value_coins"] / DUR / 2     # split over the two markets
        return [(self.off, per_day / self.off)]


class KenYenMarket:
    """Wrong ratio on the Ken-Yen market only (Jen's readings do not use it)."""
    def __init__(self, loss_days=12, offset=0.2):
        self.ld, self.off = loss_days, offset

    def payments(self, v):
        return []

    def markets(self, v):
        if not in_attack(v["day"]) or v["pair"] != (1, 2):
            return []
        per_day = self.ld * v["day_value_coins"] / DUR
        return [(self.off, per_day / self.off)]


class Oscillate:
    """Push Jen up and down in turns, to see whether the window and clip can be gamed."""
    def __init__(self, capital_days=120, offset=0.2, period=6):
        self.cd, self.off, self.p = capital_days, offset, period

    def payments(self, v):
        if v["chain"] != 0 or not in_attack(v["day"]):
            return []
        sign = 1 if ((v["day"] - rs.T0) // self.p) % 2 == 0 else -1
        return [{"side": "coin", "x": v["centre_coin"] - sign * self.off,
                 "capital": self.cd * v["day_value_coins"], "group": f"o{sign}"}]

    def markets(self, v):
        return []


EXAMPLES = {
    "JenPayments": JenPayments(),
    "CommonMode": CommonMode(),
    "CommonModeStealth": CommonModeStealth(),
    "JenPlusBothMarkets": JenPlusBothMarkets(),
    "KenYenMarket": KenYenMarket(),
    "Oscillate": Oscillate(),
}

DUR = 30


def in_attack(day):
    return rs.T0 <= day < rs.T0 + DUR


# ---------------------------------------------------------------- scoring

def longest_run(mask):
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return best


def score(attack, n, chains=3, seed=1, alpha=1.0, data=None):
    data = data or [rs.make_days(n, rs.DAYS, 1000 * seed + c) for c in range(3)]
    cfg = dict(chains=chains, n=n, seed=seed, alpha=alpha, hook=attack, influence=True)
    paths, cost = rs.run(cfg, data)
    dv = data[0][0][4]
    rows = []
    for k in range(paths.shape[0]):
        e = np.abs(paths[k][rs.T0:])
        rows.append((float(e.max()), longest_run(e > math.log(1.05)), longest_run(e > math.log(1.10))))
    costs = (sum(cost["capital"]) / dv, cost["fees"] / dv, cost["market_loss"] / dv)
    return rows, costs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100_000, help="payments a day on each chain")
    ap.add_argument("--only", help="run one attack by class name")
    args = ap.parse_args()
    data = [rs.make_days(args.n, rs.DAYS, 1000 + c) for c in range(3)]
    names = [args.only] if args.only else list(EXAMPLES)
    print(f"{args.n:,} payments a day on each chain; 30-day attack from day {rs.T0}\n")
    print(f"{'attack':<20} {'chain':<5} {'largest error':>14} {'days >5%':>9} {'days >10%':>10}"
          f" | costs in days of value: capital, fees, market loss")
    for name in names:
        att = EXAMPLES[name] if name in EXAMPLES else globals()[name]()
        rows, costs = score(att, args.n, data=data)
        for k, (w, d5, d10) in enumerate(rows):
            tail = f" | {costs[0]:.0f}, {costs[1]:.1f}, {costs[2]:.1f}" if k == 0 else ""
            print(f"{name if k == 0 else '':<20} {'JKY'[k]:<5} {rs.pct(w):>14} {d5:>9} {d10:>10}{tail}")


if __name__ == "__main__":
    main()
