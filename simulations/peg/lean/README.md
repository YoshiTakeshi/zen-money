# ZenPeg: machine-checked properties of Zen's peg

`ZenPeg.lean` states Zen's peg rules in integer fixed-point units (as a node computes them) and proves their key properties in Lean 4. It uses Lean's core only, with no external library. Every theorem was checked with Lean 4.15.0, with no `sorry`, using only Lean's standard axioms.

## Run it

1. Install Lean: `curl https://elan.lean-lang.org/elan-init.sh -sSf | sh`
2. In this folder: `lake build ZenPeg ZenArbitrage` (or `lean ZenPeg.lean` and `lean ZenArbitrage.lean`)

No output means every proof checked.

## What is proved

| # | Theorem | In plain words |
|---|---|---|
| 1 | `speed_bound` | After n days, S is within n·2.9% + 10% of where the anchor started, whatever anyone does. No amount of money makes S jump. |
| 2 | `coin_days_bound` | A coin counts at most once per rest period, weighted by min(age, 30)/30. Over D days, capital C counts at most C·(D+30)/30, about C/30 a day, however it is cycled. |
| 3 | `rank_shift_upper`, `rank_shift_lower` | k fake payments shift the rank of any price by at most k. If fakes are fewer than 40% of payments, every value in the middle 20% stays between honest values. |
| 4 | `capital_needed` | Holding 40% of a day's weight, with capital that counts C/30 a day, needs C ≥ 20 × the honest weight. |
| 5 | `influence_total` | A receiver group that keeps disagreeing loses 1/5 of its influence a day, so over any attack it adds at most 5 days' worth of its starting influence. |
| 6 | `med3_one_corrupted`, `med3_outside_needs_two` | With one of three readings corrupted, the median stays inside the honest band. To push it outside, two readings must be corrupted. |
| 7 | `common_mode_own`, `common_mode_through` | Pushing all three chains by the same amount gives exactly the same nine readings as a real equal move of all three metals. No rule using only chain data can tell them apart. |
| 7b | `single_push_visible` | A push on one chain does not appear in that chain's readings through its partners. |
| 8 | `attack_cost_lower` | Every day S is pushed outside the honest band costs at least the cheapest pair of readings. Over n days, the cost is at least n × that pair. |
| 8b | `attack_cost_scales`, `attack_cost_volume` | That minimum cost scales exactly with honest volume: k times the payments and trade means k times the cost. |
| 8c | `days_needed` | A push of size Δ needs at least (Δ − 2·band)/anchor days. |
| 9 | `contraction_strict`, `contraction_none` | If any shops price from the metal coin, each reading strictly shrinks the error. If none do, the error never shrinks. |

## What the proofs assume (read before quoting them)

- They are about the **rules as written here**, not about the Rust node. To connect them, generate test cases from these definitions and check the node agrees.
- **Units:** 1 unit = 1/10,000 of a natural log. ANCHOR = 286 (log 1.029), BAND = 953 (log 1.10).
- **Breakdown (3)** counts payments one by one. With weights, treat a payment of weight w as w unit payments.
- **Cost (8)** takes the cost of corrupting each reading for a day as given: about 20 × honest weight in capital for a chain's own payments (theorem 4), and a wrong-ratio volume of 2/3 of the market's honest volume for a market. "Corrupted" means a reading outside the honest band. The market cost is not derived from a model of order books.
- **Convergence (9)** is the simplified model in which a share p/q of coin-priced value comes from shops that price from the metal coin.
- **Common mode (7)** is a limit, not a guarantee: a push on all three chains at once is bounded only by theorems 1 and 5 and by outside metal prices.
- Nothing here proves how people behave: that shops price from the metal coin, that markets are liquid, or that one person controlling many accounts is costly.

## ZenArbitrage.lean: arbitrage theorems

| # | Theorem | In plain words |
|---|---|---|
| A | `band_path` | If no single link (physical/digital swap, exchange pair, transport between cities) offers a profit beyond its round-trip cost, two places joined by a chain of links differ by at most the chain's total cost. |
| B | `printing_band` | If neither printing nor melting a coin is profitable, its value lies between its melt value and its printing cost. |
| B' | `digital_anchored` | With swaps between physical and digital coins at par, the digital coin is within swap cost + printing or melting cost of the metal. This bounds even a push on all three digital coins together, which chain data alone cannot detect. |
| C | `attack_cost` | If arbitrage volume grows with the gap beyond cost (volume = D × excess), holding a gap of at least Δ for T days costs the attacker at least T × D × (Δ − c)². |
| C' | `attack_cost_depth` | k times the trade depth means k times the minimum cost. |
| | `no_cost_within_band` | A gap inside the round-trip cost costs nothing: arbitrage starts only beyond it. |

Assumptions: arbitrageurs can enter freely and have capital; physical coins can be checked cheaply; swap points between physical and digital coins exist; metal can be bought to print. Theorem C assumes the linear response of arbitrage volume, which is checked by simulation, not proved.
