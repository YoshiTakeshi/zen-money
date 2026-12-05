#!/usr/bin/env python3
"""
arbitrage_sim.py - checks Theorems C and D by simulation.

THEOREM C (cost of holding a gap). An attacker keeps the value of the unit on one link
(e.g. digital Jen against physical Sen, or the Jen-Ken order book) off by a gap G.
Arbitrageurs each have their own round-trip cost, spread evenly between 0 and 2c (so the
average is c). Each day, every arbitrageur whose cost is below the gap trades q units,
and the attacker loses G on every unit (the arbitrageur keeps G minus its own cost).
We compare the attacker's measured loss with the theorem's lower bound T x D x (G - c)^2,
where D is the trade depth (extra arbitrage volume per unit of gap beyond c).

THEOREM D (how long an attack survives). Arbitrageurs arrive at random, at a rate
lambda x (G - c) a day (more profit, more of them). Each one that arrives brings capital
K and takes the attacker's mispriced trades, costing him K x (G - c). He gives up when
his budget B is spent. With B = 0 the first arrival ends the attack, and
    P(attack survives n days) = exp(-lambda x n x (G - c))        (exact)
With a budget, the attack survives while fewer than B / (K (G - c)) arrivals have come:
a Poisson count, so survival still falls off quickly once n x lambda x (G - c) passes
that number. We print a Bitcoin-style table: chance that an attack of each budget
survives n days.

Run: python3 arbitrage_sim.py   (seconds). Needs numpy.
"""
import math

import numpy as np

rng = np.random.default_rng(1)


def theorem_c():
    lines = ["THEOREM C: attacker's loss holding a gap G for T = 30 days, round-trip cost c = 3%",
             f"{'gap G':>7} {'arbitrageurs':>13} {'measured loss':>14} {'bound T*D*(G-c)^2':>18} {'ratio':>7}"]
    c, T, q = 0.03, 30, 1.0
    for n_arb in (100, 1000):
        costs = rng.uniform(0, 2 * c, n_arb)
        D = n_arb * q / (2 * c)                 # extra volume per unit of gap beyond c
        for G in (0.04, 0.06, 0.10, 0.20):
            loss = 0.0
            for _ in range(T):
                noise = rng.lognormal(0, 0.3, n_arb)        # day-to-day appetite
                trading = costs < G
                loss += (q * noise[trading]).sum() * G * math.exp(-0.045)   # mean of noise = 1
            bound = T * D * max(0.0, G - c) ** 2
            lines.append(f"{G:>7.0%} {n_arb:>13} {loss:>14.1f} {bound:>18.1f} {loss / bound if bound else float('inf'):>7.2f}")
    lines.append("ratio >= 1 while the gap is below 2c: the attacker loses at least the bound, and ten times the")
    lines.append("arbitrageurs means ten times the loss. Above 2c every arbitrageur is already trading, volume stops")
    lines.append("growing, and the loss is only capacity x gap: the quadratic bound needs arbitrage capacity that keeps")
    lines.append("growing with the gap. With a fixed capacity V, the loss is at least T x V x G (linear in the gap).")
    return lines


def survival(B, K, lam, G, c, n_days, runs=20000):
    e = G - c
    rate = lam * e
    need = math.floor(B / (K * e)) + 1          # arrivals needed to exhaust the budget
    arrivals = rng.poisson(rate * n_days, runs)
    return float((arrivals < need).mean())


def theorem_d():
    lines = ["", "THEOREM D: chance that an attack holding a gap survives n days",
             "arbitrageurs arrive at rate 2 x (G - c) per day per % of gap beyond cost (lambda = 200);",
             "each brings capital K = 1 day of the link's honest volume; round-trip cost c = 3%; gap G = 10%",
             f"{'attacker budget (days of volume)':>34} " + " ".join(f"{f'n={n}':>9}" for n in (1, 3, 7, 14, 30, 60))]
    c, G, lam, K = 0.03, 0.10, 200, 1.0
    for B in (0, 0.5, 1, 2, 5, 10):
        cells = [survival(B, K, lam, G, c, n) for n in (1, 3, 7, 14, 30, 60)]
        lines.append(f"{B:>34} " + " ".join(f"{x:>9.4f}" for x in cells))
    lines.append(f"(with no budget the exact formula exp(-lambda n (G-c)) gives "
                 f"{math.exp(-lam * 1 * (G - c)):.1e} after one day)")
    lines.append("")
    lines.append("same, with a smaller gap G = 5% (less profit, so fewer arbitrageurs come):")
    lines.append(f"{'attacker budget (days of volume)':>34} " + " ".join(f"{f'n={n}':>9}" for n in (1, 3, 7, 14, 30, 60)))
    for B in (0, 0.5, 1, 2, 5, 10):
        cells = [survival(B, K, lam, 0.05, c, n) for n in (1, 3, 7, 14, 30, 60)]
        lines.append(f"{B:>34} " + " ".join(f"{x:>9.4f}" for x in cells))
    return lines


def main():
    text = "\n".join(theorem_c() + theorem_d())
    print(text)
    open("arbitrage_results.txt", "w").write(text + "\n")


if __name__ == "__main__":
    main()
