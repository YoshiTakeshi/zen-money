#!/usr/bin/env python3
"""
metallic_sim.py - one speed for all three chains, or a speed per chain from the
metallic means.

The metallic means are the golden ratio (1+sqrt5)/2 = 1.618, the silver ratio 1+sqrt2 =
2.414 and the bronze ratio (3+sqrt13)/2 = 3.303. Golden Yen, Silver Ken and Bronze Jen
take them as speed factors, scaled so that Ken keeps the paper's speed:
    Jen 3.303/2.414 = 1.368    Ken 1.000    Yen 1.618/2.414 = 0.670
A factor scales the day clip (10%), the band (10%), the anchor (2.9%/day) and how fast
the day window forgets old days (window weights raised to the factor).

Measured for each chain: normal noise, days to follow a real 50% rise of its own metal,
and the rotation attack (influence rule defeated) on all three chains, with and without
the coin penalty (rule 2.6), 30 and 60 days.

Run: python3 metallic_sim.py   (a few minutes). Needs numpy and robust_sim.py.
"""
import math
import numpy as np
import robust_sim as rs

PHI, SILVER, BRONZE = (1 + 5 ** .5) / 2, 1 + 2 ** .5, (3 + 13 ** .5) / 2
SETS = {"same speed (paper)": [1.0, 1.0, 1.0],
        "metallic (Jen fast, Yen slow)": [BRONZE / SILVER, 1.0, PHI / SILVER]}
NAMES = ["Jen (bronze)", "Ken (silver)", "Yen (gold)"]


def follow_days(p):
    bad = np.where(np.abs(p[rs.T0:]) > rs.LN5)[0]
    return 0 if len(bad) == 0 else (None if bad[-1] >= len(p) - rs.T0 - 1 else int(bad[-1]) + 1)


def attack(data, speeds, size, dur, coin_pen):
    worst = np.zeros(3)
    run10 = np.zeros(3, int)
    for off in (0.03, 0.08, 0.2, 0.5):
        for sg in (1, -1):
            P = rs.run(dict(chains=3, n=0, seed=1, attack="all3", size=size, dur=dur, off=off, sign=sg,
                            influence=False, coin_penalty=coin_pen, speeds=speeds, all_paths=True), data)
            for k in range(3):
                e = np.abs(P[k][rs.T0:])
                if e.max() > worst[k]:
                    worst[k] = e.max()
                    best = cur = 0
                    for x in e > math.log(1.10):
                        cur = cur + 1 if x else 0
                        best = max(best, cur)
                    run10[k] = best
    return worst, run10


def main():
    lines = []
    for n in (10_000, 100_000):
        data = [rs.make_days(n, rs.DAYS, 1000 + c) for c in range(3)]
        lines.append(f"\n===== {n:,} payments a day on each chain =====")
        for label, sp in SETS.items():
            lines.append(f"\n{label}: speed factors Jen {sp[0]:.3f}, Ken {sp[1]:.3f}, Yen {sp[2]:.3f}")
            q = rs.run(dict(chains=3, n=n, seed=1, speeds=sp, all_paths=True), data)
            fol = []
            for k in range(3):
                p = rs.run(dict(chains=3, n=n, seed=1, speeds=sp, move="up50", move_chain=k, all_paths=True), data)
                fol.append(follow_days(p[k]))
            lines.append(f"{'':<34}" + "".join(f"{nm:>16}" for nm in NAMES))
            lines.append(f"{'normal days, 95% within':<34}" + "".join(f"{rs.pct(np.quantile(np.abs(q[k][30:]), .95)):>16}" for k in range(3)))
            lines.append(f"{'own metal +50%: days to follow':<34}" + "".join(f"{('never' if f is None else str(f) + 'd'):>16}" for f in fol))
            for cp in (False, True):
                for dur in (30, 60):
                    w, r = attack(data, sp, 120, dur, cp)
                    lab = f"rotation, all 3, {dur}d" + (" + coin penalty" if cp else "")
                    lines.append(f"{lab:<34}" + "".join(f"{rs.pct(w[k]) + f' ({r[k]}d>10%)':>16}" for k in range(3)))
        print("\n".join(lines[-40:]), flush=True)
    open("metallic_results.txt", "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
