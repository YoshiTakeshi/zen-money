#!/usr/bin/env python3
"""
shopratio_sim.py - read S from each shop's OWN ratio instead of pooling all goods.

Pooled reading (current): typical ordinary payment / typical coin-priced price, over all
goods. Honest log prices spread about 1.0 (a bread vs a phone), so a small share of fake
weight moves the middle a lot.

Shop-ratio reading (proposal): a shop that takes both coin-priced and ordinary payments
for its own goods gives its own ratio, base units per coin. Honest shop ratios differ only
by noise and small pricing differences (assumed spread SIGMA_SHOP, 3% by default, plus
sampling noise). The day's reading is the value-weighted middle 20% of shop ratios.

Attack: the fixed wrong level from round 3 (fake shops always 'off' cheaper in coins), on
all three chains, capital in days of one chain's coin-priced value, influence rules off
(they do not stop this attack), 60 days. Same smoothing and median of three as robust_sim.

Run: python3 shopratio_sim.py
"""
import math
import numpy as np
import robust_sim as rs

SIGMA_SHOP = 0.03
GRID = np.arange(-1.5, 1.5, 0.001)


def shop_reading(rng, H, n_shops, a, off):
    """Middle 20% of shop ratios (log), honest weight H spread over n_shops, plus fakes."""
    w = rng.lognormal(0, 1, n_shops)
    w = w / w.sum() * H
    x = rng.normal(0, SIGMA_SHOP, n_shops) + rng.normal(0, 0.003)     # small common day noise
    if a > 0:
        x = np.append(x, -off)
        w = np.append(w, a)
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w)
    tot = cw[-1]
    start = cw - w
    take = np.clip(np.minimum(cw, 0.6 * tot) - np.maximum(start, 0.4 * tot), 0, None)
    return float((x * take).sum() / take.sum())


def run(n, size, off, dur, mode, seed=1, data=None):
    rng = np.random.default_rng(seed)
    sms = [rs.Smoother(0.0) for _ in range(3)]
    path = []
    n_shops = max(20, int(n * rs.COIN_SHARE / 50))           # ~50 coin-priced payments per shop a day
    for d in range(rs.DAYS):
        att = rs.T0 <= d < rs.T0 + dur
        ys = []
        for c in range(3):
            ha, hc, ho, wsum, vsum, wosum, vosum = data[c][d]
            a = size * vsum / 30 * (wsum / vsum) if att else 0.0
            if mode == "pooled":
                y = rs.trimmed(ho) - rs.trimmed(ha, [(rs.trimmed(ha) - off, a)] if a else ())
            else:
                y = -shop_reading(rng, wsum, n_shops, a, off)      # cheaper in coins -> S up
            ys.append(y)
        if d >= 10:
            mk = {(i, j): rng.normal(0, rs.X_NOISE * 0.3) for (i, j) in ((0, 1), (0, 2), (1, 2))}
            zs = []
            for c in range(3):
                via = [ys[o] + (mk[(c, o)] if (c, o) in mk else -mk[(o, c)]) for o in range(3) if o != c]
                zs.append(float(np.median([ys[c]] + via)))
        else:
            zs = ys
        for c in range(3):
            sms[c].step(zs[c], 0.0, warm=d < 10)
        path.append(sms[0].logS)
    return np.array(path)


def worst(n, size, dur, mode, data):
    best, b10 = 0.0, 0
    for off in (0.03, 0.08, 0.18, 0.4, 0.8):
        e = np.abs(run(n, size, off, dur, mode, data=data)[rs.T0:])
        if e.max() > best:
            best = e.max()
            cur = b10 = 0
            for x in e > math.log(1.10):
                cur = cur + 1 if x else 0
                b10 = max(b10, cur)
    return best, b10


def main():
    for n in (10_000, 100_000):
        data = [rs.make_days(n, rs.DAYS, 1000 + c) for c in range(3)]
        q = {m: np.quantile(np.abs(run(n, 0, 0, 60, m, data=data)[30:]), .95) for m in ("pooled", "shop")}
        print(f"\n{n:,} payments a day, all three chains pushed at a fixed wrong level, 60 days")
        print(f"normal days (95% within): pooled {rs.pct(q['pooled'])}, shop ratios {rs.pct(q['shop'])}")
        print(f"{'capital per chain':>18} {'pooled (current)':>20} {'shop ratios':>16}")
        for size in (2, 4, 8, 13, 20, 40, 80):
            p, s = worst(n, size, 60, "pooled", data), worst(n, size, 60, "shop", data)
            print(f"{str(size) + ' days':>18} {rs.pct(p[0]) + f' ({p[1]}d>10%)':>20} {rs.pct(s[0]) + f' ({s[1]}d>10%)':>16}")


if __name__ == "__main__":
    main()
