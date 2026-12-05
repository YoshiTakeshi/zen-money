#!/usr/bin/env python3
"""
zen_world_sim.py - physical coins, digital coins and Zen's exchange together.

For each metal (Jen/Sen copper, Ken/Ten silver, Yen/Ren gold), one step per day:

PHYSICAL COINS
  * value of one physical coin in goods, P (log, 0 = normal). Shops price in the coin.
  * coins in circulation N (normal = 1). If coins become scarce (N < 1) they buy more:
        d lnP = 0.02 x (1 - N)            (prices in coins adjust slowly)
  * anyone can PRINT coins when a coin is worth more than its metal plus making cost
    (3% above normal): new coins = 0.5 x premium per day, at most PRINT_CAP of the stock
    a day (how fast metal can be found and printed). Coins are MELTED when worth less than
    2% below normal.
  * counterfeits: fakes add to circulation and make shops wary: a share F of fakes lowers
    what shops give for a coin by F x 2 (they price in the risk). People test coins, so
    fakes are found and removed at a rate of 1/30 a day.

DIGITAL COINS (the peg)
  * each chain reads its own coin from shop ratios: honest shops' readings centre on the
    physical coin's value (shops accept both at par), spread 5%; the chain takes the
    value-weighted middle 20%. An attacker adds fake shops at a wrong level.
  * then the median of three: own reading, and each partner's own reading times the
    exchange ratio; then the paper's slow smoothing. Result: the digital coin's value D.

EXCHANGE (built into Zen): order books for Jen-Ken, Jen-Yen, Ken-Yen. Honest traders
  quote the ratio of what the coins buy; ratios wander 1% a day. An attacker can place
  orders at a wrong ratio. The day's ratio is the middle 20% of traded volume.

ARBITRAGE (wallets, automatic): when a price is off by more than the round-trip cost
  ROUND_TRIP, arbitrageurs act, and their action grows with the profit:
  * digital vs physical: they swap physical coins for digital at par and spend them at
    shops, i.e. honest coin-priced payments at the physical value, weight
    ARB_STRENGTH x (gap - cost)/cost x the honest weight (up to 3x);
  * on the exchange: they take mispriced orders, volume growing the same way.

ATTACKS (from day 100, 60 days; sizes in days of one chain's coin-priced value)
  hoard        : someone buys up 30% of physical Ten coins and holds them
  counterfeit  : fake Ten coins equal to 15% of circulation enter over 30 days
  digital      : fake shops on Jen at a wrong level, 60 days of capital
  exchange     : wrong ratios on both of Jen's markets, losing 40 days of value
  combined     : hoard Ten + fake shops on Ken (60 days) + wrong ratios on both Ken markets
                 (losing 40 days of value)
Measured: largest gap between digital and physical coin (the peg), largest change of the
physical coin's value (prices in coins), and days until the gap is back under 2%.

Run: python3 zen_world_sim.py   (about a minute). Needs numpy and robust_sim.py.
"""
import math

import numpy as np

import robust_sim as rs

DAYS, T0, DUR = 400, 100, 60
SIG_SHOP, X_NOISE = 0.05, 0.01
EX_MULT = 2.0
NAMES = ["Jen/Sen", "Ken/Ten", "Yen/Ren"]
CAP_DAYS, LOSS_DAYS = 60, 40      # attacker's capital (fake shops) and market losses, days of value


def middle20(x, w):
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w)
    tot = cw[-1]
    st = cw - w
    take = np.clip(np.minimum(cw, 0.6 * tot) - np.maximum(st, 0.4 * tot), 0, None)
    return float((x * take).sum() / take.sum())


SHOP_X = np.sort(np.random.default_rng(3).normal(0, SIG_SHOP, 400))
EX_X = np.sort(np.random.default_rng(4).normal(0, X_NOISE, 400))


def reading(centre, honest_w, extra):
    """Middle 20% of honest readings around `centre` plus extra (x, weight) lumps."""
    x = np.concatenate([SHOP_X + centre, [e[0] for e in extra]])
    w = np.concatenate([np.full(len(SHOP_X), honest_w / len(SHOP_X)), [e[1] for e in extra]])
    return middle20(x, w)


def arb_weight(gap, cost, strength, base):
    over = abs(gap) - cost
    return 0.0 if over <= 0 else min(3.0, strength * over / cost) * base


def run(attack=None, round_trip=0.03, arb=1.0, print_cap=0.005, seed=1, cross=False,
        cross_share=0.2, fake_cross_days=0.0, weighted=False):
    """cross: shops priced in two coins ("1 Ten or 60 Sen") give a second reading of each
    pair's ratio from payments alone. Each pair's ratio is then the median of: the
    exchange, the cross-coin shops, and the exchange ratio implied through the third coin.
    fake_cross_days: the attacker also runs fake two-coin shops on Jen's pairs, with this
    much capital (days of one chain's coin-priced value), at his wrong ratio."""
    rng = np.random.default_rng(seed)
    lnP = np.zeros(3)                 # physical coin value (log, goods)
    N = np.ones(3)                    # coins in circulation (normal = 1)
    fake = np.zeros(3)                # share of fakes in circulation
    hoard = np.zeros(3)
    sms = [rs.Smoother(0.0) for _ in range(3)]
    H = 1.0                           # honest coin-priced weight per day (normalised)
    out = {"gap": [], "lnP": [], "D": []}
    for d in range(DAYS):
        att = attack is not None and T0 <= d < T0 + DUR
        # ---------------- physical side
        if att and attack in ("hoard", "combined"):
            target = 0.30
            take = min(0.03, max(0.0, target - hoard[1]))    # buys over about 10 days
            hoard[1] += take
            N[1] -= take
        if not att and hoard[1] > 0 and d >= T0 + DUR:      # releases the hoard afterwards
            give = min(0.03, hoard[1])
            hoard[1] -= give
            N[1] += give
        if att and attack == "counterfeit" and d < T0 + 30:
            fake[1] += 0.005
            N[1] += 0.005
        found = fake / 30
        fake -= found
        N -= found
        trust = -2 * fake                                   # shops price in the risk of fakes
        for i in range(3):
            lnP[i] += 0.02 * (1 - N[i])                     # scarcity raises the coin's value
            lnP[i] = max(-1.0, min(1.0, lnP[i]))
            prem = lnP[i] - math.log(1.03)
            if prem > 0:
                N[i] += min(print_cap, 0.5 * prem)          # people print new coins
            elif lnP[i] < math.log(0.98):
                N[i] -= min(0.005, 0.5 * (math.log(0.98) - lnP[i]))   # coins are melted
            lnP[i] += -0.05 * lnP[i] * (N[i] >= 1)          # with enough coins, prices settle back
        phys = lnP + trust                                  # what one physical coin buys
        # ---------------- digital side: each chain's own reading
        own = []
        for i in range(3):
            extra = []
            gap = (sms[i].logS - phys[i])
            aw = arb_weight(gap, round_trip, arb, H)
            if aw:
                extra.append((phys[i], aw))                 # arbitrageurs pay at the physical value
            if att and ((attack == "digital" and i == 0) or (attack == "combined" and i == 1)):
                extra.append((phys[i] + 0.18, CAP_DAYS / 30 * 0.55 * H))   # fake shops, 18% off
            own.append(reading(phys[i], H * 0.55, extra))
        # ---------------- exchange
        mk, cs = {}, {}
        for (i, j) in ((0, 1), (0, 2), (1, 2)):
            true = phys[i] - phys[j]
            centre = true + rng.normal(0, X_NOISE * 0.3)
            extra = []
            hit = att and ((attack == "exchange" and i == 0) or
                           (attack == "combined" and 1 in (i, j)))
            if hit:
                off = 0.18 if (attack == "exchange" or i == 1) else -0.18
                vol = LOSS_DAYS / DUR * H / abs(off)
                extra.append((centre + off, vol))
                published = sms[i].logS - sms[j].logS
                aw = arb_weight(published - true + off, round_trip, arb, EX_MULT * H)
                if aw:
                    extra.append((centre, aw))                # takers at the true ratio
            x = np.concatenate([EX_X + centre, [e[0] for e in extra]])
            w = np.concatenate([np.full(len(EX_X), EX_MULT * H / len(EX_X)), [e[1] for e in extra]])
            mk[(i, j)] = middle20(x, w)
            if cross:
                hw = cross_share * 0.55 * H
                ex = []
                if att and fake_cross_days and ((attack == "exchange" and i == 0) or
                                                (attack == "combined" and 1 in (i, j))):
                    off = 0.18 if (attack == "exchange" or i == 1) else -0.18
                    ex.append((true + off, fake_cross_days / 30 * 0.55 * H))
                cs[(i, j)] = reading(true, hw, ex)
        if cross:
            m3 = dict(mk)
            for (i, j, k) in ((0, 1, 2), (0, 2, 1), (1, 2, 0)):
                # third vote: the same ratio implied by the OTHER pairs' two-coin shops
                c_ik = cs[(i, k)] if (i, k) in cs else -cs[(k, i)]
                c_jk = cs[(j, k)] if (j, k) in cs else -cs[(k, j)]
                votes = [m3[(i, j)], cs[(i, j)], c_ik - c_jk]
                if weighted:
                    # each vote counts by the honest volume behind it
                    hw = cross_share * 0.55 * H
                    wts = [EX_MULT * H, hw, hw / 2]
                    o = np.argsort(votes)
                    cw = np.cumsum(np.array(wts)[o])
                    mk[(i, j)] = float(np.array(votes)[o][np.searchsorted(cw, cw[-1] / 2)])
                else:
                    mk[(i, j)] = float(np.median(votes))
        for i in range(3):
            via = [own[j] + (mk[(i, j)] if (i, j) in mk else -mk[(j, i)]) for j in range(3) if j != i]
            z = float(np.median([own[i]] + via))
            sms[i].step(z, 0.0, warm=d < 10)
        D = np.array([s.logS for s in sms])
        out["gap"].append(D - phys)
        out["lnP"].append(phys.copy())
        out["D"].append(D)
    return {k: np.array(v) for k, v in out.items()}


def summarise(r):
    gap = np.abs(r["gap"][T0:])
    moveP = np.abs(r["lnP"][T0:])
    res = []
    for i in range(3):
        g = gap[:, i]
        bad = np.where(g > math.log(1.02))[0]
        rec = 0 if len(bad) == 0 else (None if bad[-1] >= len(g) - 1 else int(bad[-1]) - DUR + 1)
        res.append((g.max(), moveP[:, i].max(), rec))
    return res


def main():
    lines = []
    attacks = ["hoard", "counterfeit", "digital", "exchange", "combined"]
    for rt in (0.01, 0.03, 0.10):
        lines.append(f"\n===== arbitrage round-trip cost {int(rt * 100)}% =====")
        lines.append(f"{'attack':<26} {'coin':<9} {'peg gap (digital vs physical)':>30} {'physical coin value moved':>26} {'gap back under 2%':>18}")
        for at in attacks:
            for label, kw in (("", {}), (" (no arbitrage)", {"arb": 0.0}), (" (no printing)", {"print_cap": 0.0})):
                if label == " (no printing)" and at not in ("hoard", "combined"):
                    continue
                if label == " (no arbitrage)" and rt != 0.03:
                    continue
                s = summarise(run(at, round_trip=rt, **kw))
                for i in range(3):
                    if s[i][0] < 0.01 and s[i][1] < 0.01 and i != {"digital": 0, "exchange": 0}.get(at, 1):
                        continue
                    rec = "never" if s[i][2] is None else ("at once" if s[i][2] <= 0 else f"{s[i][2]}d after")
                    lines.append(f"{at + label:<26} {NAMES[i]:<9} {rs.pct(s[i][0]):>30} {rs.pct(s[i][1]):>26} {rec:>18}")
    text = "\n".join(lines)
    print(text)
    open("zen_world_results.txt", "w").write(text + "\n")


def cross_test():
    lines = ["\n===== two-coin shops as a second source of each ratio (no arbitrage, to isolate it) ====="]
    lines.append(f"{'attack':<58} {'coin':<9} {'peg gap':>9} {'back under 2%':>15}")
    cases = [("exchange", "exchange: wrong ratios on both Jen markets (40 days lost)", {}),
             ("combined", "combined: hoard Ten + fake shops + both Ken markets", {})]
    for at, label, kw in cases:
        for cr, fc, tag in ((False, 0, "exchange only"), (True, 0, "+ two-coin shops"),
                            (True, 30, "+ two-coin shops, attacker fakes them (30 days)"),
                            (True, 60, "+ two-coin shops, attacker fakes them (60 days)")):
            r = run(at, arb=0.0, cross=cr, fake_cross_days=fc)
            s = summarise(r)
            i = 0 if at == "exchange" else 1
            rec = "never" if s[i][2] is None else ("at once" if s[i][2] <= 0 else f"{s[i][2]}d after")
            lines.append(f"{label + ', ' + tag:<58} {NAMES[i]:<9} {rs.pct(s[i][0]):>9} {rec:>15}"[:200])
    text = "\n".join(lines)
    print(text)
    with open("zen_world_results.txt", "a") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    import sys
    if "--cross" in sys.argv:
        cross_test()
    else:
        main()
        cross_test()
