#!/usr/bin/env python3
"""
robust_sim.py - a broad robustness test of Zen's peg, on one chain and on three.

Every payment of every day is drawn (1,000 to 1,000,000 a day), then summarised
into fine histograms of log price (0.2% bins), so all later runs are fast.

RULES (no bonds, no locks, no interest)
  reading   S_day = middle-20% of ordinary payments / middle-20% of coin-priced prices,
            both value-weighted, in logs
  counting  value x coin-days: money under 3 days old counts 0, older counts
            min(age, 30)/30; honest money is on average 20 days old
  influence a receiver whose prices disagree with the median by >3% loses 20% of its
            influence a day (regains 5% a day when it agrees); applies to receivers
            of coin-priced payments
  smoothing Fibonacci day window, 10% day clip, anchor 2.9%/day, band 10%
  3 chains  each chain's day value = median(own reading, via each of the two others),
            via j = S_j(own payments only) + log market ratio of the day's i-j auctions.
            (The paper uses j's published S; that version is run for comparison and
            couples the chains' errors: see sections 2 and 3.)

HONEST WORLD
  30% of payments coin-priced; a share ALPHA of that value comes from shops that
  price from the physical coin, the rest convert at the chain's own S.
  Exchange: each pair trades EX_MULT x one chain's daily coin-priced value at
  coin-quoted ratios that wander about 1% a day around the true metal ratio.

ATTACKS (each at the price offset and direction that hurts most)
  pay      fake coin-priced payments on Jen (capital C, counts C/30 a day)
  ord      fake ordinary payments on Jen (big self-payments)
  creep    small-offset coin-priced push held 90 days
  mkt1     wrong-ratio orders on the Jen-Ken market (money lost to other traders)
  mkt2     the same on both of Jen's markets
  pay+mkt1 payments on Jen and the Jen-Ken market together
  jen+ken  fake payments on Jen and on Ken together (pushing both the same way)
Attacker money is given in DAYS of Jen's coin-priced value, so volumes compare.
Market budgets are money he LOSES to other traders over the attack.

DEFENDERS: honest people who answer one day after the attack starts with real
payments at honest prices (share of his capital) and orders at the true ratio
(volume = share of his market volume). They earn what he loses on markets.

GENUINE MOVES: copper +50% in one step, copper -30%, and a steady 4%-a-month rise
for 6 months, to check the rules follow real changes and do not fight them.

Run:  python3 robust_sim.py            (several minutes; uses both cores)
      python3 robust_sim.py --quick    (1,000 and 100,000 payments a day only)
Needs numpy.
"""

import argparse
import itertools
import math
import multiprocessing as mp
import sys
import time

import numpy as np

# ----------------------------------------------------------------- constants
COIN_USD = 2.50
COIN_SHARE = 0.30
REST, AGE_MEAN = 3, 20.0
LO, HI, DX = -5.0, 8.0, 0.002
NB = int(round((HI - LO) / DX))
CENTERS = LO + DX * (np.arange(NB) + 0.5)
CLIP, BAND, ANCHOR = math.log(1.10), math.log(1.10), 0.00005 * 576
FIB = [1, 2, 3, 5, 8, 13, 21, 34, 55]
WEIGHTS = np.array([0.5 ** k for k, n in enumerate(FIB) for _ in range(n)])
LN5 = math.log(1.05)
X_NOISE = 0.01
KEEP = 0.20            # share of the weight averaged in the middle (0.20 = middle 20%)
DAYS, T0 = 200, 100
OFFSETS = (0.03, 0.08, 0.2, 0.5, 1.0)

# ----------------------------------------------------------------- histograms

def to_bins(x):
    return np.clip(((x - LO) / DX).astype(np.int64), 0, NB - 1)


def hist(x, w):
    return np.bincount(to_bins(x), weights=w, minlength=NB)


def trimmed(h, points=()):
    """Value-weighted mean of the middle 20% of a histogram, plus point masses."""
    if points:
        h = h.copy()
        for x, a in points:
            if a > 0:
                h[to_bins(np.array([x]))[0]] += a
    cw = np.cumsum(h)
    tot = cw[-1]
    lo, hi = (1 - KEEP) / 2 * tot, (1 + KEEP) / 2 * tot
    start = cw - h
    take = np.clip(np.minimum(cw, hi) - np.maximum(start, lo), 0, None)
    return float((CENTERS * take).sum() / take.sum())


def shift(h, s):
    """Shift a histogram by s (in log units)."""
    k = int(round(s / DX))
    if k == 0:
        return h
    out = np.zeros_like(h)
    if k > 0:
        out[k:] = h[:-k]
        out[-1] += h[-k:].sum()
    else:
        out[:k] = h[-k:]
        out[0] += h[:-k].sum()
    return out


# ----------------------------------------------------------------- honest days

def make_days(n, days, seed, age_mean=AGE_MEAN):
    """For each day: anchored coin-price hist, converting base hist (to be shifted
    by -log S), ordinary hist, and the totals needed to scale attackers."""
    rng = np.random.default_rng(seed)
    out = []
    nc = int(n * COIN_SHARE)
    no = n - nc
    for _ in range(days):
        v = 2 * np.exp(rng.standard_normal(nc))
        age = rng.exponential(age_mean, nc)
        aw = np.where(age < REST, 0.0, np.minimum(age, 30) / 30)
        p = np.where(v < 1, np.maximum(1, np.round(v * 6)) / 6, np.round(v))
        ha = hist(np.log(p), p * aw)
        hc = hist(np.log(v), v * aw)                        # converting shops, before / S
        vo = 2 * np.exp(rng.standard_normal(no))
        ago = rng.exponential(age_mean, no)
        awo = np.where(ago < REST, 0.0, np.minimum(ago, 30) / 30)
        ho = hist(np.log(vo), vo * awo)
        out.append((ha, hc, ho, float(ha.sum()), float(p.sum()), float(ho.sum()), float(vo.sum())))
    return out


# ----------------------------------------------------------------- smoothing

class Smoother:
    def __init__(self, start=0.0, speed=1.0):
        """speed scales the clip, band, anchor and how fast old days are forgotten."""
        self.f = speed
        self.clip, self.band, self.anchor = CLIP * speed, BAND * speed, ANCHOR * speed
        self.w = WEIGHTS ** speed
        self.hG, self.hD = [], []
        self.cG = self.cD = None
        self.logS = self.A = start

    def step(self, g, d, warm):
        if self.cG is not None:
            g = min(max(g, self.cG - self.clip), self.cG + self.clip)
            d = min(max(d, self.cD - self.clip), self.cD + self.clip)
        self.hG.insert(0, g)
        self.hD.insert(0, d)
        del self.hG[len(WEIGHTS):], self.hD[len(WEIGHTS):]
        w = self.w[:len(self.hG)]
        self.cG = float((w * self.hG).sum() / w.sum())
        self.cD = float((w * self.hD).sum() / w.sum())
        t = self.cG - self.cD
        if warm:
            self.logS = self.A = t
            return t
        self.logS = min(max(t, self.A - self.band), self.A + self.band)
        self.A += min(max(self.logS - self.A, -self.anchor), self.anchor)
        return self.logS


# ----------------------------------------------------------------- one run

HONEST_EX = np.sort(np.random.default_rng(5).standard_normal(3000)) * X_NOISE


def market_reading(rng, true_ratio, att_vol, att_off, def_vol, ex_value):
    """Middle-20% of one day's auction ratios (log)."""
    centre = true_ratio + rng.standard_normal() * X_NOISE * 0.3
    vals = HONEST_EX + centre
    w = np.full(len(vals), ex_value / len(vals))
    pts = []
    if att_vol > 0:
        pts.append((centre + att_off, att_vol))
    if def_vol > 0:
        pts.append((centre, def_vol))
    if pts:
        xs = np.concatenate([vals, [p[0] for p in pts]])
        ws = np.concatenate([w, [p[1] for p in pts]])
        o = np.argsort(xs)
        vals, w = xs[o], ws[o]
    cw = np.cumsum(w)
    tot = cw[-1]
    start = cw - w
    take = np.clip(np.minimum(cw, (1 + KEEP) / 2 * tot) - np.maximum(start, (1 - KEEP) / 2 * tot), 0, None)
    return float((vals * take).sum() / take.sum())


def run(cfg, data):
    """cfg: dict with chains (1 or 3), attack, size, off, sign, defend, alpha,
    influence, move, dur, ex_mult, start. data: list of per-chain day lists.
    Returns Jen's log error path (S minus truth)."""
    three = cfg["chains"] == 3
    nch = 3 if three else 1
    rng = np.random.default_rng(cfg.get("seed", 1) + 99)
    speeds = cfg.get("speeds", [1.0, 1.0, 1.0])
    sms = [Smoother(math.log(cfg.get("start", 1.0)), speeds[k]) for k in range(nch)]
    # each chain's S from its OWN payments only, used by the others for cross readings
    own_sms = [Smoother(math.log(cfg.get("start", 1.0))) for _ in range(nch)]
    cross = cfg.get("cross", "own")
    warm_days = 10 if cfg.get("start", 1.0) == 1.0 else 0
    alpha = cfg.get("alpha", 1.0)
    attack, size, off, sign = cfg.get("attack"), cfg.get("size", 0.0), cfg.get("off", 0.0), cfg.get("sign", 1)
    dur = cfg.get("dur", 30)
    defend = cfg.get("defend", 0.0)
    infl_on = cfg.get("influence", True)
    day_value_coins = data[0][0][4]                      # Jen coin-priced value a day, in coins
    ex_value = cfg.get("ex_mult", 2.0) * day_value_coins
    infl = 1.0
    hook = cfg.get("hook")
    hinfl = {}                      # influence of each attacker receiver group (hook API)
    cost = {"fees": 0.0, "market_loss": 0.0, "capital": [0.0] * nch}
    paths = [[] for _ in range(nch)]
    path = []
    for d in range(DAYS):
        # true value of each coin (log), relative to the start
        u = [0.0] * nch
        mv = cfg.get("move")
        mc = cfg.get("move_chain", 0)
        if mc < nch:
            if mv == "up50" and d >= T0:
                u[mc] = math.log(1.5)
            elif mv == "down30" and d >= T0:
                u[mc] = math.log(0.7)
            elif mv == "trend" and d >= T0:
                u[mc] = math.log(1.04) * min(d - T0, 90) / 30
        att = attack is not None and T0 <= d < T0 + dur
        dfn = att and defend > 0 and d >= T0 + 1
        coin_att = attack in ("pay", "creep", "pay+mkt1", "jen+ken", "all3")
        reads = []
        for c in range(nch):
            ha, hc, ho, wsum, vsum, wosum, vosum = data[c][d]
            sm = sms[c]
            # coin side: anchored shops + converting shops (who divide by the chain's S)
            hcoin = alpha * ha + (1 - alpha) * shift(hc, u[c] - sm.logS) if alpha < 1 else ha
            # (converting shops price at market value / S; anchored ones in physical coins)
            pts_c, pts_o = [], []
            centre_c = sm.cD if sm.cD is not None else 0.0
            centre_o = sm.cG if sm.cG is not None else 0.0
            target = (c == 0 or (attack in ("jen+ken", "all3") and c == 1)
                      or (attack == "all3" and c == 2))
            if att and coin_att and target:
                a = size * day_value_coins / 30 * (wsum / vsum)
                if infl_on:
                    a *= infl
                if cfg.get("coin_penalty") and off > math.log(1.03):
                    a /= 5.57          # rule 2.6: ~1 in 5.6 of his spends can disagree
                pts_c.append((centre_c - sign * off, a))
                if dfn:
                    pts_c.append((trimmed(hcoin), defend * size * day_value_coins / 30 * (wsum / vsum)))
            if att and attack == "ord" and c == 0:
                a = size * day_value_coins / 30 * (wosum / vosum)
                pts_o.append((centre_o + sign * off, a))
                if dfn:
                    pts_o.append((trimmed(ho) + u[c], defend * a))
            if hook is not None:
                honest_c = trimmed(hcoin)
                honest_o = trimmed(shift(ho, u[c])) if u[c] else trimmed(ho)
                view = {"day": d, "chain": c, "truth": u[c], "S": [sms[k].logS for k in range(nch)],
                        "own_S": [own_sms[k].logS for k in range(nch)],
                        "centre_coin": centre_c, "centre_ord": centre_o,
                        "honest_coin_mid": honest_c, "honest_ord_mid": honest_o,
                        "day_value_coins": day_value_coins}
                for p in hook.payments(view) or []:
                    side, x, capital, group = p["side"], p["x"], p["capital"], p.get("group", "default")
                    key = (c, side, group)
                    inf = hinfl.get(key, 1.0)
                    scale = (wsum / vsum) if side == "coin" else (wosum / vosum)
                    w = capital / 30 * scale * (inf if infl_on else 1.0)   # coin-days: C/30 a day
                    (pts_c if side == "coin" else pts_o).append((x, w))
                    mid = honest_c if side == "coin" else honest_o
                    hinfl[key] = inf * 0.8 if abs(x - mid) > math.log(1.03) else min(1.0, inf * 1.05)
                    cost["fees"] += 0.01 * capital / 30
                    cost["capital"][c] = max(cost["capital"][c], capital)
            g = trimmed(shift(ho, u[c]), pts_o) if (u[c] or pts_o) else trimmed(ho)
            dm = trimmed(hcoin, pts_c) if pts_c else trimmed(hcoin)
            reads.append((g, dm))
        if att and coin_att and infl_on and off > math.log(1.03):
            infl *= 0.8
        elif not att:
            infl = min(1.0, infl * 1.05)

        if three and d >= 10:
            # market readings for pairs (0,1), (0,2), (1,2): log of (i coins per j coin) error
            mk = {}
            for (i, j) in ((0, 1), (0, 2), (1, 2)):
                av, ao, dv = 0.0, 0.0, 0.0
                hit = att and ((attack in ("mkt1", "pay+mkt1") and (i, j) == (0, 1))
                               or (attack == "mkt2" and i == 0))
                if hit:
                    loss_per_day = cfg.get("mkt_size", size) * day_value_coins / dur
                    av, ao = loss_per_day / max(off, 1e-6), sign * off
                    if dfn:
                        dv = defend * av
                if hook is not None:
                    view = {"day": d, "pair": (i, j), "true_ratio": u[i] - u[j],
                            "S": [sms[k].logS for k in range(3)], "own_S": [own_sms[k].logS for k in range(3)],
                            "ex_value_coins": ex_value, "day_value_coins": day_value_coins}
                    for (o_, vol_) in hook.markets(view) or []:
                        if vol_ > 0 and o_ != 0:
                            av, ao = vol_, o_
                            cost["market_loss"] += vol_ * abs(o_)
                mk[(i, j)] = market_reading(rng, u[i] - u[j], av, ao, dv, ex_value)
            new = []
            for c in range(3):
                own = reads[c][0] - reads[c][1]
                via = []
                for o in range(3):
                    if o == c:
                        continue
                    r = mk[(c, o)] if (c, o) in mk else -mk[(o, c)]
                    base_o = own_sms[o].logS if cross == "own" else sms[o].logS
                    via.append(base_o + r)
                new.append(float(np.median([own] + via)))
            for c in range(3):
                g, dm = reads[c]
                sms[c].step(dm + new[c], dm, warm=d < warm_days)
                own_sms[c].step(g, dm, warm=d < warm_days)
        else:
            for c in range(nch):
                sms[c].step(*reads[c], warm=d < warm_days)
                own_sms[c].step(*reads[c], warm=d < warm_days)
        path.append(sms[0].logS - u[0])
        for k in range(nch):
            paths[k].append(sms[k].logS - u[k])
    if hook is not None:
        return np.array(paths), cost
    if cfg.get("all_paths"):
        return np.array(paths)
    return np.array(path)


# ----------------------------------------------------------------- metrics

def metrics(p, dur):
    seg = np.abs(p[T0:])
    worst = float(seg.max())
    after = np.abs(p[T0 + dur:])
    rec = None
    for i in range(len(after)):
        if (after[i:] < LN5).all():
            rec = i
            break
    return worst, rec


def pct(x):
    return f"{100 * (math.exp(x) - 1):.1f}%"


# ----------------------------------------------------------------- experiments

DATA = {}


def init_worker(volumes, seeds, quick):
    global DATA
    DATA = load(volumes, seeds)


def load(volumes, seeds):
    data = {}
    for n in volumes:
        for s in seeds:
            data[(n, s)] = [make_days(n, DAYS, 1000 * s + c) for c in range(3)]
    return data


def worst_over(cfg):
    """Best attack over offsets and both directions; returns (worst, recovery)."""
    best = (0.0, 0)
    for off, sign in itertools.product(OFFSETS if cfg["attack"] != "creep" else (0.02, 0.03),
                                       (1, -1)):
        c = dict(cfg, off=off, sign=sign)
        if c["attack"] == "creep":
            c["dur"] = 90
        p = run(c, DATA[(c["n"], c["seed"])])
        w, r = metrics(p, c.get("dur", 30))
        if w > best[0]:
            best = (w, r)
    return cfg, best


def task(cfg):
    if cfg.get("attack"):
        return worst_over(cfg)
    p = run(cfg, DATA[(cfg["n"], cfg["seed"])])
    if cfg.get("move") or cfg.get("start", 1.0) != 1.0:
        bad = np.where(np.abs(p[T0 if cfg.get("move") else 0:]) > LN5)[0]
        fol = 0 if len(bad) == 0 else (None if bad[-1] >= len(p) - (T0 if cfg.get("move") else 0) - 1 else int(bad[-1]) + 1)
        return cfg, (float(np.abs(p[T0 + 60:] if cfg.get("move") else p[150:]).max()), fol)
    seg = np.abs(p[30:])
    return cfg, (float(np.quantile(seg, 0.95)), float(seg.max()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    volumes = [1_000, 100_000] if args.quick else [1_000, 10_000, 100_000, 1_000_000]
    seeds = [1, 2]
    t0 = time.time()

    jobs = []
    base = dict(influence=True, alpha=1.0, defend=0.0, ex_mult=2.0)
    for n, s, ch in itertools.product(volumes, seeds, (1, 3)):
        b = dict(base, n=n, seed=s, chains=ch)
        # quiet days with different shares of anchored shops
        for a in (1.0, 0.8, 0.5):
            jobs.append(dict(b, kind="quiet", alpha=a))
        # convergence from a wrong start
        for st in (3.0, 1 / 3):
            jobs.append(dict(b, kind="start", alpha=0.8, start=st))
        # genuine moves
        for mv in ("up50", "down30", "trend"):
            jobs.append(dict(b, kind="move", move=mv))
        # attacks
        atts = ["pay", "ord", "creep"] + (["mkt1", "mkt2", "pay+mkt1", "jen+ken"] if ch == 3 else [])
        for at in atts:
            for size in (1, 4, 12, 40, 120):
                for dfd in (0.0, 0.5, 1.0):
                    if at in ("mkt1", "mkt2") and size > 40:
                        continue
                    jobs.append(dict(b, kind="attack", attack=at, size=size, defend=dfd,
                                     mkt_size=size / 10 if at == "pay+mkt1" else size))
        # attack without the influence rule, for comparison
        for size in (4, 40):
            jobs.append(dict(b, kind="attack", attack="pay", size=size, influence=False))
        # the paper's cross reading (through the other chains' published S), for comparison
        if ch == 3:
            for st in (3.0, 1 / 3):
                jobs.append(dict(b, kind="start", alpha=0.8, start=st, cross="published"))
            for mv in ("up50", "down30", "trend"):
                jobs.append(dict(b, kind="move", move=mv, cross="published"))
            for size in (1, 4, 12, 40, 120):
                jobs.append(dict(b, kind="attack", attack="jen+ken", size=size, cross="published"))
        # thin markets and older/younger honest money
        if ch == 3:
            for size in (1, 4):
                jobs.append(dict(b, kind="attack", attack="mkt1", size=size, ex_mult=0.2, tag="thin"))
    print(f"{len(jobs)} runs", flush=True)

    global DATA
    DATA = load(volumes, seeds)                 # built once; workers share it (fork)
    print(f"payments drawn in {time.time() - t0:.0f} s", flush=True)
    with mp.Pool(2) as pool:
        results = pool.map(task, jobs, chunksize=4)
    print(f"done in {time.time() - t0:.0f} s\n")
    import pickle
    with open("robust_results.pkl", "wb") as f:
        pickle.dump(results, f)
    report(results, volumes)


def report(results, volumes):
    from collections import defaultdict
    R = defaultdict(list)
    DEF = {"alpha": 1.0, "start": 1.0, "defend": 0.0, "influence": True, "cross": "own"}
    KEYS = ("kind", "n", "chains", "alpha", "start", "move", "attack", "size", "defend", "influence", "tag", "cross")

    def norm(d):
        return tuple((k, d.get(k, DEF.get(k))) for k in KEYS)

    for cfg, val in results:
        R[norm(cfg)].append(val)

    def get(**kw):
        return R.get(norm(kw), [])

    def fmt_attack(vals):
        if not vals:
            return "-"
        w = max(v[0] for v in vals)
        recs = [v[1] for v in vals]
        rec = "never" if any(r is None for r in recs) else f"{max(recs)}d"
        return f"{pct(w)} ({rec})"

    lines = []
    P = lines.append
    P("=" * 100)
    P("1. NORMAL DAYS (no attacker): 95% of days within / worst day, worst of 2 seeds")
    P(f"{'payments/day':>13} {'chains':>7} " + " ".join(f"{'shops from coin ' + str(int(a * 100)) + '%':>24}" for a in (1.0, 0.8, 0.5)))
    for n in volumes:
        for ch in (1, 3):
            cells = []
            for a in (1.0, 0.8, 0.5):
                v = get(kind="quiet", n=n, chains=ch, alpha=a, influence=True)
                cells.append(f"{pct(max(x[0] for x in v))} / {pct(max(x[1] for x in v))}")
            P(f"{n:>13,} {ch:>7} " + " ".join(f"{c:>24}" for c in cells))

    P("\n2. CONVERGENCE from a wrong start (80% of shops price from the coin): days until within 5%")
    P(f"{'payments/day':>13} {'chains':>7} {'start 3x too high':>18} {'start 3x too low':>17}")
    for n in volumes:
        for ch, cr in ((1, "own"), (3, "own"), (3, "published")):
            cells = []
            for st in (3.0, 1 / 3):
                v = get(kind="start", n=n, chains=ch, alpha=0.8, start=st, influence=True, cross=cr)
                f = [x[1] for x in v]
                cells.append("never" if any(x is None for x in f) else f"day {max(f)}")
            lab = f"{ch}" + (" (paper)" if cr == "published" else "")
            P(f"{n:>13,} {lab:>11} {cells[0]:>18} {cells[1]:>17}")

    P("\n3. GENUINE METAL MOVES on Jen: days until S follows within 5% (and later worst error)")
    P(f"{'payments/day':>13} {'chains':>7} {'copper +50%':>16} {'copper -30%':>16} {'+4%/month 3 mo':>16}")
    for n in volumes:
        for ch, cr in ((1, "own"), (3, "own"), (3, "published")):
            cells = []
            for mv in ("up50", "down30", "trend"):
                v = get(kind="move", n=n, chains=f"{ch}" if False else ch, move=mv, influence=True, cross=cr)
                f = [x[1] for x in v]
                cells.append(("never" if any(x is None for x in f) else f"{max(f)}d") + f" ({pct(max(x[0] for x in v))})")
            lab = f"{ch}" + (" (paper)" if cr == "published" else "")
            P(f"{n:>13,} {lab:>11} " + " ".join(f"{c:>16}" for c in cells))

    names = {"pay": "fake coin-priced payments", "ord": "fake ordinary payments",
             "creep": "slow creep, 90 days", "mkt1": "wrong ratio on Jen-Ken market (size = days of value LOST)",
             "mkt2": "wrong ratio on both Jen markets (size = days of value LOST)",
             "pay+mkt1": "payments on Jen + Jen-Ken market (market loss = size/10)",
             "jen+ken": "fake payments on Jen AND Ken together"}
    P("\n4. ATTACKS on Jen: largest move of S (days to recover within 5% after it ends)")
    P("   size = attacker's money in days of Jen's coin-priced value; worst of offsets, directions, 2 seeds")
    for at in ("pay", "ord", "creep", "mkt1", "mkt2", "pay+mkt1", "jen+ken"):
        P(f"\n   {at}: {names[at]}")
        P(f"{'payments/day':>13} {'chains':>7} {'defenders':>10} " + " ".join(f"{str(s) + ' days':>16}" for s in (1, 4, 12, 40, 120)))
        for n in volumes:
            for ch in ((3,) if at in ("mkt1", "mkt2", "pay+mkt1", "jen+ken") else (1, 3)):
                for dfd in (0.0, 0.5, 1.0):
                    cells = [fmt_attack(get(kind="attack", n=n, chains=ch, attack=at, size=s, defend=dfd, influence=True))
                             for s in (1, 4, 12, 40, 120)]
                    P(f"{n:>13,} {ch:>7} {('none' if dfd == 0 else f'{dfd:g}x'):>10} " + " ".join(f"{c:>16}" for c in cells))

    P("\n   jen+ken with the paper's cross reading (through published S), no defenders")
    for n in volumes:
        cells = [fmt_attack(get(kind="attack", n=n, chains=3, attack="jen+ken", size=s, cross="published")) for s in (1, 4, 12, 40, 120)]
        P(f"{n:>13,} {'3 (paper)':>7} {'none':>10} " + " ".join(f"{c:>16}" for c in cells))

    P("\n5. Same payment attack WITHOUT the influence rule (no defenders)")
    P(f"{'payments/day':>13} {'chains':>7} {'4 days':>16} {'40 days':>16}")
    for n in volumes:
        for ch in (1, 3):
            cells = [fmt_attack(get(kind="attack", n=n, chains=ch, attack="pay", size=s, defend=0.0, influence=False)) for s in (4, 40)]
            P(f"{n:>13,} {ch:>7} {cells[0]:>16} {cells[1]:>16}")

    P("\n6. THIN MARKETS (exchange volume 0.2x instead of 2x a day's value), Jen-Ken market attack")
    P(f"{'payments/day':>13} {'1 day lost':>16} {'4 days lost':>16}")
    for n in volumes:
        cells = [fmt_attack(get(kind="attack", n=n, chains=3, attack="mkt1", size=s, defend=0.0, influence=True, tag="thin")) for s in (1, 4)]
        P(f"{n:>13,} {cells[0]:>16} {cells[1]:>16}")

    text = "\n".join(lines)
    print(text)
    with open("robust_results.txt", "w") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main()
