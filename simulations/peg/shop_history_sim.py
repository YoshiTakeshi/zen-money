#!/usr/bin/env python3
"""
shop_history_sim.py - shop-level readings, with each shop's own history.

Everything here comes from payments alone: the chain sees, for every receiving
address, what came in (coin-priced or ordinary, how much, from whom) and what went out.

HONEST WORLD (one chain; a push on all three chains together behaves the same, because
the median of three cannot see a common push)
  * M shops (about one per 100 payments a day), sizes lognormal.
  * Each shop sells its own mix of goods, both coin-priced and ordinary. Its ratio
    (typical ordinary payment / typical coin price) is noisy because the chain does not
    know what was bought: goods inside one shop spread about 0.5 in log price, so a
    shop with n payments of each kind a day has noise ~ 0.5*sqrt(2/n). The chain uses
    each shop's ratio over its last 7 days of payments.
  * Each shop also has a lasting pricing difference between its coin prices and its
    ordinary prices: SIGMA_SHOP (5% by default).
  * A share PRIVACY of shops uses a new address for each sale: they cannot be grouped
    and do not count.

READINGS compared
  pooled        : the current reading (middle 20% of all ordinary minus all coin prices)
  shop          : middle 20% of shop ratios, weighted by each shop's counted coin-days today
  shop+history  : the same, but a shop's weight is capped by its MEDIAN daily weight over
                  the last 90 days, so a new or suddenly busy shop counts little
  (+ per-payer cap and loop rule: costs only, see below)

ATTACKER: fake shops that always sell OFF cheaper in coins (the round-3 attack), with
capital in days of the chain's coin-priced value (counts capital/30 a day by coin-days).
  fresh    : opens his shops when the attack starts
  prepared : runs them at honest-looking prices for PREP days first, to build history
Per-payer cap (one payer may supply at most 2% of a shop's weight) means at least 50
funded payer accounts; the loop rule (money that came from the shop's own recent payees
does not count) means one extra hop, about 1% more fees. Both are costs, not limits.

Run: python3 shop_history_sim.py
"""
import math
import numpy as np
import robust_sim as rs

DAYS, T0, DUR = 320, 220, 60
SIGMA_SHOP = 0.05
INSHOP = 0.5
PRIVACY = 0.0
PREP = 120
HIST = 90


def middle20(x, w):
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w)
    tot = cw[-1]
    start = cw - w
    take = np.clip(np.minimum(cw, 0.6 * tot) - np.maximum(start, 0.4 * tot), 0, None)
    return float((x * take).sum() / take.sum())


def run(n, mode, size=0.0, off=0.0, prep=0, seed=1, data=None):
    rng = np.random.default_rng(seed)
    M = max(30, n // 100)
    size_w = rng.lognormal(0, 1, M)
    size_w /= size_w.sum()
    pay_per_shop = np.maximum(2, n * size_w)                     # payments a day per shop
    bias = rng.normal(0, SIGMA_SHOP, M)
    visible = rng.random(M) >= PRIVACY
    K = 50                                                       # attacker's fake shops
    hist_h = np.zeros((HIST, M))                                 # honest daily weights, last 90 days
    hist_a = np.zeros((HIST, K))
    ratio_buf = np.zeros((7, M))
    sm = rs.Smoother(0.0)
    path = []
    dv = data[0][4]
    for d in range(DAYS):
        dd = data[d % len(data)]
        ha, hc, ho, wsum, vsum, wosum, vosum = dd
        # honest shops: today's counted weight and today's ratio sample
        w_today = wsum * size_w * rng.uniform(0.8, 1.2, M)
        noise = INSHOP * np.sqrt(2 / pay_per_shop) * rng.standard_normal(M)
        ratio_buf[d % 7] = bias + noise
        r_shop = ratio_buf.mean(axis=0) if d >= 7 else ratio_buf[: d + 1].mean(axis=0)
        hist_h[d % HIST] = w_today
        # attacker
        att = T0 <= d < T0 + DUR
        prepping = prep > 0 and T0 - prep <= d < T0
        a_total = size * dv / 30 * (wsum / vsum) if (att or prepping) else 0.0
        a_each = np.full(K, a_total / K)
        hist_a[d % HIST] = a_each
        a_ratio = -off if att else 0.0                           # cheaper in coins -> pushes S up
        if mode == "pooled":
            pts = [(rs.trimmed(ha) - off, a_total)] if att else []
            y = rs.trimmed(ho) - rs.trimmed(ha, pts)
        else:
            if mode == "shop+history":
                cap_h = np.median(hist_h[: min(d + 1, HIST)], axis=0) if d >= 1 else w_today
                cap_a = np.median(hist_a[: min(d + 1, HIST)], axis=0)
                if d + 1 < HIST:                                 # days before the shop existed count as 0
                    cap_a = np.median(np.vstack([hist_a[: d + 1], np.zeros((HIST - d - 1, K))]), axis=0)
                wh = np.minimum(w_today, cap_h)
                wa = np.minimum(a_each, cap_a)
            else:
                wh, wa = w_today, a_each
            x = np.concatenate([r_shop[visible], np.full(K, a_ratio)])
            w = np.concatenate([wh[visible], wa])
            keep = w > 0
            y = -middle20(x[keep], w[keep])
        sm.step(y, 0.0, warm=d < 10)
        path.append(sm.logS)
    return np.array(path)


def worst(n, mode, size, prep, data):
    best, run10 = 0.0, 0
    for off in (0.03, 0.08, 0.18, 0.4):
        e = np.abs(run(n, mode, size, off, prep, data=data)[T0:])
        if e.max() > best:
            best = e.max()
            cur = run10 = 0
            for z in e > math.log(1.10):
                cur = cur + 1 if z else 0
                run10 = max(run10, cur)
    return best, run10


def cell(r):
    return f"{rs.pct(r[0])} ({r[1]}d)"


def main():
    global SIGMA_SHOP, PRIVACY
    out = []
    for n in (10_000, 100_000):
        data = rs.make_days(n, 200, 1000)
        out.append(f"\n===== {n:,} payments a day; push held 60 days; largest error (days above 10%) =====")
        q = {m: np.quantile(np.abs(run(n, m, data=data)[30:]), .95) for m in ("pooled", "shop", "shop+history")}
        out.append("normal days, 95% within: " + ", ".join(f"{m} {rs.pct(v)}" for m, v in q.items()))
        out.append(f"{'capital':>9} {'pooled':>14} {'shop, fresh':>14} {'shop+hist, fresh':>17} {'shop, prepared':>15} {'shop+hist, prepared':>20}")
        for size in (4, 8, 13, 20, 40):
            r = [worst(n, "pooled", size, 0, data), worst(n, "shop", size, 0, data),
                 worst(n, "shop+history", size, 0, data), worst(n, "shop", size, PREP, data),
                 worst(n, "shop+history", size, PREP, data)]
            out.append(f"{str(size) + ' days':>9} " + " ".join(f"{cell(x):>{wd}}" for x, wd in zip(r, (14, 14, 17, 15, 20))))
        print("\n".join(out[-8:]), flush=True)
    # sensitivity at 100,000 a day, 20 days of capital, prepared attacker
    data = rs.make_days(100_000, 200, 1000)
    out.append("\n===== sensitivity, 100,000 a day, 20 days of capital, prepared attacker, shop+history =====")
    for sig in (0.03, 0.05, 0.10, 0.20):
        SIGMA_SHOP = sig
        out.append(f"shops' lasting pricing difference {int(sig * 100)}%: {cell(worst(100_000, 'shop+history', 20, PREP, data))}")
    SIGMA_SHOP = 0.05
    for pv in (0.3, 0.6):
        PRIVACY = pv
        out.append(f"{int(pv * 100)}% of shops use fresh addresses (do not count): {cell(worst(100_000, 'shop+history', 20, PREP, data))}")
    PRIVACY = 0.0
    out.append("\nAttacker costs not in the table: preparing his shops for "
               f"{PREP} days costs about {PREP} x 1% x (capital/30) in fees, i.e. {PREP * 0.01 / 30:.0%} of his capital;"
               " the per-payer cap needs 50+ funded payer accounts; the loop rule adds about 1% fees per hop.")
    text = "\n".join(out)
    print(text[text.index("===== sensitivity"):])
    open("shop_history_results.txt", "w").write(text + "\n")


if __name__ == "__main__":
    main()
