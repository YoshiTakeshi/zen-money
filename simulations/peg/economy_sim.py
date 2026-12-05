#!/usr/bin/env python3
"""
economy_sim.py - does an activity-linked coin weight help an economy through a slowdown?

A small model economy, one step per day, two kinds of households:
  savers  (70%): hold balances of about 60 days of income, no debt
  debtors (30%): hold about 10 days of income, owe about 180 days of income in BASE UNITS
                 (a loan taken before the slowdown), and pay 0.02%/day of it as interest

Prices: shops set prices in COINS (they price from the metal coin) and adjust them slowly:
each day by -0.2% x (shortfall of sales below normal). Output = spending (demand decides
output when prices are sticky). Income = output, shared equally.

Spending per day = (half of expected income + half fixed needs
                    + 0.4%/day x (real balance - usual balance) +/- interest)
                   x (1 - confidence shock) x waiting factor x fee factor
  (households spend their income and move slowly back toward their usual balance;
   a balance that buys more than usual - the real-balance effect - raises spending)
  waiting factor = exp(-SIGMA x expected 30-day gain of holding money in goods):
                   if people expect their balance to buy more next month, they wait.
  Expectations are adaptive: the average change of the last 30 days, projected.

SHOCK: from day 100 to day 280, households lose confidence and cut spending by 8%.

THREE DESIGNS (same shock):
  peg       : S follows the metal: 1 Jen = 1 Sen; S stays put (metal value constant)
  activity  : S follows activity: S_target = S0 x (output / normal)^BETA, moved at most
              2.9% a day through a 20-day smoothing, as Zen's rules would
  fee       : S follows the metal, and the standard fee falls with activity:
              fee = 1% x (output / normal)^4, between 0.25% and 1%

Measured: lowest output, total output lost, days to recover to 99%, lowest price level in
coins, highest debt burden of debtors (debt / income, in goods), and how much people
held back (savers' balance at the end).

Each design is run for several assumptions about how strongly people wait for cheaper
prices (SIGMA = 0, 1, 3) and how strongly S follows activity (BETA = 0.5, 1).

Run: python3 economy_sim.py    (seconds; writes economy_results.txt and economy.png)
"""
import math

import numpy as np

DAYS, SHOCK_START, SHOCK_END, SHOCK = 720, 100, 280, 0.08
MPC_INC, WEALTH_EFF = 0.92, 0.004
KAPPA = 0.002


def run(design, sigma=1.0, beta=1.0):
    S0 = 1.0                       # base units per coin (normalised)
    S, S_s = S0, S0
    p = 1.0                        # price level in coins (goods per coin = 1/p)
    y_norm = 1.0
    share = {"sav": 0.7, "debt": 0.3}
    bal = {"sav": 60.0 * S0, "debt": 10.0 * S0}       # base units per household of the group
    debt_base = 180.0 * S0
    target = {"sav": 60.0, "debt": 10.0}                       # usual balances, in goods
    hist_S, hist_p = [S0] * 31, [1.0] * 31
    y = y_norm
    ybar = y_norm
    out = {k: [] for k in ("y", "p", "S", "burden", "fee", "bal")}
    for t in range(DAYS):
        shock = SHOCK if SHOCK_START <= t < SHOCK_END else 0.0
        fee = 0.01
        if design == "fee":
            fee = min(0.01, max(0.0025, 0.01 * (y / y_norm) ** 4))
        # expected 30-day gain of holding money, in goods: money in coins = bal/S, goods cost p
        dlnS = (math.log(hist_S[-1]) - math.log(hist_S[-31]))
        dlnp = (math.log(hist_p[-1]) - math.log(hist_p[-31]))
        gain = -(dlnS + dlnp)      # S falling or prices falling -> holding money gains
        wait = math.exp(-sigma * max(-0.5, min(0.5, gain)))
        fee_factor = (1 - fee) / (1 - 0.01)
        spend = {}
        for g in share:
            real_bal = bal[g] / S / p                           # balance, in goods
            # spending: half follows expected income (last month), half is needs that do not
            # move with income; plus or minus a slow move toward the usual balance
            c = 0.5 * ybar + 0.5 * y_norm + WEALTH_EFF * (real_bal - target[g])
            if g == "debt":                                     # slow move toward the usual balance
                c -= 0.0002 * debt_base / S / p                 # interest, fixed in base units
            else:                                               # savers are the lenders: they
                c += 0.0002 * debt_base / S / p * share["debt"] / share["sav"]   # receive it
            spend[g] = max(0.0, c * (1 - shock) * wait * fee_factor)
        y_new = sum(share[g] * spend[g] for g in share)
        # balances in base units: income in, spending out (all valued at today's S and p)
        for g in share:
            flow = (y_new - spend[g]) * S * p
            if g == "debt":
                flow -= 0.0002 * debt_base
            else:
                flow += 0.0002 * debt_base * share["debt"] / share["sav"]
            bal[g] = max(0.0, bal[g] + flow)
        y = y_new
        ybar += (y - ybar) / 30
        p *= math.exp(max(-0.01, min(0.01, KAPPA * (y / y_norm - 1))))
        if design == "activity":
            S_tgt = S0 * (y / y_norm) ** beta
            S_s += (S_tgt - S_s) / 20
            S *= math.exp(max(-0.0286, min(0.0286, math.log(S_s / S))))
        hist_S.append(S)
        hist_p.append(p)
        out["y"].append(y)
        out["p"].append(p)
        out["S"].append(S)
        out["burden"].append((debt_base / S / p) / max(y, 1e-9))
        out["fee"].append(fee)
        out["bal"].append(bal["sav"] / S / p)
    return {k: np.array(v) for k, v in out.items()}


def summary(r):
    y = r["y"]
    lost = float((1 - y[SHOCK_START:]).clip(min=0).sum())
    rec = next((t - SHOCK_END for t in range(SHOCK_END, DAYS) if (y[t:] >= 0.99).all()), None)
    return dict(low=y.min(), high=y[SHOCK_START:].max(), lost=lost, rec=rec, plow=r["p"].min(), burden=r["burden"].max(),
                hoard=r["bal"][-1] / r["bal"][SHOCK_START - 1], Slow=r["S"].min())


def main():
    lines = ["Same confidence shock (spending -8% for 180 days). Output: normal = 100.", ""]
    hdr = (f"{'design':<34} {'lowest output':>14} {'highest after':>14} {'output lost':>12} {'recovery':>10} "
           f"{'lowest coin prices':>19} {'peak debt burden':>17} {'S lowest':>9}")
    for sigma in (0.0, 1.0, 3.0):
        lines.append(f"--- people's waiting for cheaper prices: SIGMA = {sigma} ---")
        lines.append(hdr)
        runs = [("peg (S follows metal)", run("peg", sigma)),
                ("activity, beta 0.5", run("activity", sigma, 0.5)),
                ("activity, beta 1", run("activity", sigma, 1.0)),
                ("peg + fees fall in slowdowns", run("fee", sigma))]
        for name, r in runs:
            s = summary(r)
            rec = "never" if s["rec"] is None else f"{s['rec']}d"
            lines.append(f"{name:<34} {100 * s['low']:>13.1f} {100 * s['high']:>14.1f} {s['lost']:>11.1f}d {rec:>10} "
                         f"{100 * s['plow']:>18.1f} {s['burden']:>16.0f}d {s['Slow']:>9.2f}")
        lines.append("")
    lines.append("output lost = days of normal output lost in total; recovery = days after the shock ends until"
                 " output stays above 99; debt burden = debtors' debt in goods / daily income;"
                 " S lowest = lowest coin weight (1.00 = metal value).")
    text = "\n".join(lines)
    print(text)
    open("economy_results.txt", "w").write(text + "\n")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for name, des, beta, col in (("peg", "peg", 1, "#1f5fa8"), ("activity-linked S", "activity", 1, "#c0392b"),
                                 ("peg + falling fees", "fee", 1, "#2e8b57")):
        r = run(des, 1.0, beta)
        t = np.arange(DAYS)
        ax[0].plot(t, 100 * r["y"], color=col, label=name)
        ax[1].plot(t, 100 * r["p"] * r["S"], color=col, label=name)
        ax[2].plot(t, r["burden"], color=col, label=name)
    for a, ttl in zip(ax, ("Output (normal = 100)", "Prices in base units (start = 100)",
                           "Debtors' burden (debt / daily income)")):
        a.axvspan(SHOCK_START, SHOCK_END, color="#ddd", alpha=0.6, lw=0)
        a.set_title(ttl, fontsize=10)
        a.set_xlabel("day")
    ax[0].legend(fontsize=8)
    fig.suptitle("Confidence shock (grey), people wait moderately (SIGMA = 1)", fontsize=11)
    fig.tight_layout()
    fig.savefig("economy.png", dpi=130)


if __name__ == "__main__":
    main()
