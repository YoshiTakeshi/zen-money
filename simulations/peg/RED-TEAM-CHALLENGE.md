# Red-team challenge: break Zen's peg

You are asked to break a decentralized peg. Zen has three metal coins (gold, silver, copper) and, for each, a digital coin on its own chain. Each chain measures, from its own payments, how many of its base units buy what one metal coin buys. The three chains also trade with each other on three markets and read each other through them. There is no oracle, no custodian, no bond, no lock and no interest.

Your goal is to find a way to move a coin's measured value away from the metal (or freeze it, or profit from it) that the rules below do not stop, or that costs less than the defenders can answer. Attacks on the rules themselves (the spec) count as much as attacks inside the simulation.

The paper that explains the design is attached as `Zen-A-Peer-to-Peer-Electronic-Peg-System.pdf`. This file is the precise version.

---

## 1. Objects

| Name | Meaning |
|---|---|
| Metal coins | Ren 4 g gold, Ten 3 g silver, Sen 2 g copper |
| Digital coins / chains | Yen (gold), Ken (silver), Jen (copper), one chain each |
| Base unit | Smallest amount a chain counts. Balances are kept in base units. |
| S (coin weight) | Base units per digital coin. Measured by the chain, written in every block. Goal: 1 digital coin buys what 1 metal coin buys. |
| T | The truth: base units that actually buy what one metal coin buys. Unknown to the chain. |
| Error | x = log(S / T). |
| Day | 576 blocks on Jen (2.5 min), 288 on Ken (5 min), 96 on Yen (15 min). |

## 2. Rules of one chain

**2.1 Payment types.** A coin-priced payment states which block's S it uses (the block height is part of the payment). Its amount must be an exact whole number of sixths of that S, and the named block must be at most one day old (576 blocks on Jen) when the payment is included. Every other payment is *ordinary*. Only payments that pay at least the standard fee (1% on Jen) count. A random amount is coin-priced by accident with probability about 1/(S/6). *Changed in round 3:* naming the block means a block producer who holds a payment back cannot turn it into an ordinary payment; it stays coin-priced for a whole day.

**2.2 Counting (coin-days).** Each account tracks how long its coins have rested. Coins younger than the rest period (3 days) count 0. Older coins count `value × min(age_days, 30) / 30`. Each coin counts at most once per rest period, whoever's account it passes through. Net effect used in the models: capital C can add at most C/30 of counted value per day, however it is cycled.

**2.3 The reading.** Each day:
`reading = typical ordinary payment (base units) / typical coin-priced price (coins)`
where "typical" = value-weighted mean of the middle 20% (sort by log price, drop the outer 40% of weight on each side), using the coin-days weights. The day slides: at every block the oldest block of the day leaves and the newest joins.

**2.4 Receivers and influence (corrected in round 3).** A receiving account counts only up to its own rested balance (nothing is locked; spending its coins stops it counting). Each receiver has an influence in [0, 1], starting at 0 for a new receiver and growing 5% a day while it agrees. Agreement is judged on **change, not level**, because shops sell different goods and their coin prices always differ: every day, each receiver's value-weighted 30-day change in its own coin prices is compared with the median receiver's 30-day change. If they differ by more than 3%, its influence falls by 20% that day. A receiver with less than 30 days of history has no change to compare and keeps influence 0. The rule applies to receivers of coin-priced payments; ordinary payments have no coin price and are covered by 2.6. No coins are ever taken.

*Known weakness (round 2 result):* influence is tracked per account, so an attacker who rotates his fake payments over several prepared accounts lets each one recover before reuse, and the rule stops working. Rule 2.6 was added for this.

**2.6 Coin penalty (new in round 3).** The penalty also follows the coins that paid. Each coin carries a multiplier in [0, 1]. A coin used in a payment to a receiver that is disagreeing (2.4) loses 20% of its multiplier. The multiplier is regained only by being **spent** in payments that agree, 5% per such spend; it does not recover while the coin rests. A coin counts `value × coin-days factor × multiplier`. Because recovery needs honest spending, and spending uses up the coin's age (2.2), a pool of coins cannot be rested and refreshed at the same time, so rotating receivers or rotating coin pools does not help. At best an attacker mixes about 4.6 honest spends for each disagreeing one (ln(1/0.8) / ln(1.05)), so only about 1 in 5.6 of his counted spends pushes S. In the models this is represented by dividing an attacker's effective capital by 5.6 when his prices disagree by more than 3%.

**2.5 Smoothing.** Daily readings enter a window over past days with Fibonacci-sized groups of days (1, 2, 3, 5, 8, 13, 21, 34, 55 days), each group weighted half the previous one. A day's reading may differ from the window before it by at most 10% (clip, applied separately to the ordinary and coin-priced sides). A slow anchor A follows S by at most 2.9% a day (0.005% a block on Jen). S must stay within 10% of A. Contracts use the 30-day average of S; nothing pays out at the current S.

**2.7 Speeds per chain (round 3 proposal).** See section 11. Each chain may get its own speed factor; the clip, band, anchor and window then scale with it.

## 3. Three chains and three markets

**3.1 Markets.** Three pairs trade in open batch auctions, every trade in a batch clearing at one price: Jen–Ken, Jen–Yen, Ken–Yen. Some traders quote in coins ("1 Ken for 212 Jen"). An order at a wrong coin ratio is filled by others at a profit, so trading volume V at a ratio off by o loses about V × |o|. In the models each pair trades 2× one chain's daily coin-priced value, and honest coin ratios wander about 1% a day around the true metal ratio. The day's market ratio is the middle 20% of the day's auction ratios.

**3.2 Cross readings.** For chain i and partner j:
`reading of i through j = (j's S from its OWN payments only) × (the day's i–j coin ratio)`
Using j's published S instead would let errors pass between chains; the models show that version never recovers from a common wrong start. Do not assume it.

**3.3 Median of three.** Each chain's day value is the median of: its own reading, its reading through each of its two partners. That value then goes through the smoothing of 2.5. Every node computes all nine readings (3 own, 6 cross), so the pattern of an attack is public.

## 4. Honest world in the models

- Payments a day per chain: 1,000 / 10,000 / 100,000 / 1,000,000. 30% are coin-priced.
- Goods: price in metal coins ~ 2 × lognormal(0, 1). Shops round to sixths below 1 coin, whole coins above.
- A share α of coin-priced value comes from shops that price from the metal coin; the rest convert market prices at the chain's own S (they report S back to itself). Default α = 1; tests also use 0.8 and 0.5.
- Age of spent honest money: exponential, mean 20 days.
- One metal coin taken as $2.50, so at 1,000,000 payments a day a chain has about $2.47M of coin-priced value a day. **All attacker budgets are in days of one chain's coin-priced value**, so results compare across sizes.
- Defenders (optional): honest people who answer one day after an attack starts, with real payments at honest prices and orders at the true ratio. They earn what an attacker loses on markets.

## 5. What counts as breaking it

Any one of these, with attacker capital up to 120 days of one chain's coin-priced value held and losses (fees + market losses) up to 10 days of value, against the default honest world with no defenders:

1. **Push:** any coin's S more than 10% from the truth for 7 consecutive days, or more than 5% for 30 consecutive days.
2. **Freeze:** after a real change in one metal (for example copper +50%), S fails to come within 5% of the new truth within 120 days because of an attack or a flaw.
3. **Profit:** a strategy that ends with more value than it started with, after all costs, by exploiting the reading.
4. **Collateral damage:** honest shops losing most of their influence, or honest payments being ignored, in a way that lets the attacker steer S.
5. **Spec flaw:** a rule in sections 2–3 that cannot be implemented as written, contradicts another rule, or opens an attack the models do not represent. Explain it with an example.

Stronger results are better: lower cost, longer push, fewer chains attacked, working at larger payment volumes, working against defenders.

## 6. Baseline results (to beat)

From `robust_sim.py` (1,408 scenarios, two seeds) and `redteam.py`. Largest error of Jen's S during a 30-day attack, 100,000 payments a day, no defenders unless stated:

| Attack | Budget | One chain | Three chains |
|---|---|---|---|
| Fake coin-priced payments on Jen | 120 days capital | 17% | within noise (about 1%) |
| Same, defenders with half the money | 120 days | 7% | within noise |
| Fake payments on Jen and Ken together | 120 days each | — | 8% |
| Wrong ratio on both of Jen's markets | 12 days lost | — | 9% |
| Wrong ratio on both of Jen's markets | 40 days lost | — | 30% |
| Jen payments + both markets (redteam.py) | 120 capital + 40 lost, offset 20% | — | 16%, above 5% for 30 days |
| Common-mode: all three chains' payments pushed together | 120 days capital each | — | 7%, above 5% for about 13 days |
| Ken–Yen market only | 12 days lost | — | Jen unaffected; Yen 2% |
| Oscillating push on Jen | 120 days | — | within noise |

Normal wander (95% of days), 80% of shops pricing from the metal: 1,000/day: 7.8% one chain, 2.2% three chains; 100,000/day: 1.7% and 1.0%. Full tables: `robust_results.txt`.

## 7. Known weak spots (start here, then go further)

1. **Common-mode push.** If all three chains are pushed the same way, the coin ratios stay right and the cross-check sees nothing. Only the influence rule and the speed limits stand in the way, and world metal prices (outside the chain) are the only external witness.
2. **Markets.** Losing about 40 days of value on Jen's two markets moved Jen by 30%. How cheap is that in a thin market, or with clever timing within the batch auctions?
3. **The start.** Jen launches alone, with few payments and no partners. Expect it to be the cheapest target.
4. **Ordinary payments.** In the models the influence rule was not applied to ordinary receivers; with one chain, fake ordinary payments moved S about 30%.
5. **Influence rule.** "3% from the median receiver" uses a median of receivers that the attacker also feeds. Can he drag the median and make honest shops look like dissenters? Can he stay just inside 3% and creep?
6. **The sliding day and the clip.** Can timing (bursts at certain blocks, alternating directions) exploit the window, the clip or the anchor?
7. **Block producers.** A producer can choose which payments enter its blocks and include its own. Not modelled.
8. **Converting shops.** Shops that price by converting at S feed S back to itself. If the attacker makes S unreliable, do honest shops switch to converting and weaken the anchor?

## 8. What the models leave out (be fair, and say if you change them)

- One reading per day, not a true sliding day per block.
- Receivers are not individual accounts; the attacker's receivers are one group with one influence.
- New receivers start at full influence (worst case), and the ramp from 0 is not modelled.
- Fees are counted, but not who receives them.
- Markets are a single middle-20% ratio per day with fixed volume, not real order books.
- No network, no block producers, no wallets, no human reaction except the optional defender.

If an attack needs a change to the honest world or to these simplifications, explain why the change is realistic.

## 9. How to run and extend

Needs Python 3 and numpy.

```
python3 robust_sim.py          # the full 1,408-scenario test (about 8 minutes on 2 cores)
python3 redteam.py             # the example attacks, scored
python3 redteam.py --n 10000   # at another payment volume
```

To write an attack, copy one of the classes in `redteam.py`. Each day it is asked for fake payments per chain (`payments(view)`) and for wrong-ratio orders per market (`markets(view)`); the view shows everything public plus the true metal values. Then:

```
python3 redteam.py --only MyAttack
```

The score shows, for each chain, the largest error, the longest run of days above 5% and above 10%, and the attack's cost in days of value (capital held, fees, market losses).

## 10. What to send back

For each attack:

1. A short description in plain words.
2. The code (a class for `redteam.py`, or a change to `robust_sim.py` with a reason).
3. The score at 10,000 and 100,000 payments a day, and its cost in days of value.
4. Whether it breaks one of the criteria in section 5, and which.
5. A suggested fix to the rules, if you have one, and whether the fix hurts honest users.

Spec flaws (criterion 5) can be sent without code.

---

# Round 2: the shape-fit estimator

A second estimator is now proposed. Please attack it as well; it is the one most likely to be adopted.

## What changes

**Daily reading.** Over a learning period the chain learns the normal **shape** of honest prices on each side (coin-priced and ordinary): the value-weighted distribution of log prices, smoothed with a kernel whose width follows Silverman's rule (about 1.06 × n^(-1/5) for n payments a day). Each day the reading is the shift of that learned shape that best fits the day's payments:

`shift = argmax over mu of  sum_x sqrt( today(x) × shape(x − mu) )`

(minimum Hellinger distance). The day's reading is shift(ordinary) − shift(coin-priced). Fake payments that do not look like normal trade (a spike at one price, a bump) are discounted automatically. Before the shape is learned, the middle-20% reading is used.

**Markets** are read the same way, against a bell-shaped reference of the honest spread of auction ratios.

**Everything else is unchanged:** coin-days, the influence rule, the three-coin median vote, the Fibonacci day window, the 10% clip, the 2.9%-a-day anchor and the 10% band.

**Learning.** The shape is learned from days 10 to 59 of real chain data, so anything an attacker puts in during that time is learned too. An option keeps relearning afterwards (1/60 of the way each day, re-centred by that day's estimate).

## Files

- `kalman_sim.py`: the estimators (shape fit, robust Kalman filter, shape fit with the rules' smoothing) compared with the rules over 1,408-style scenarios. Results: `kalman_results.txt`.
- `shape_redteam.py`: an attack harness for the shape fit, with online learning and an attack hook that allows **spread-out** fake payments (any distribution of prices, not just one price). Results: `shape_redteam_results.txt`.

```
python3 shape_redteam.py                 # all built-in attacks, 10,000 and 100,000 payments a day (~4 minutes)
python3 shape_redteam.py --vols 1000     # at 1,000 payments a day
```

To add an attack, write a class with `payments(view)` and `markets(view)` as described at the top of `shape_redteam.py`, add it to `experiments()`, and run.

## Attacks already tried (largest error of Jen's S, 100,000 payments a day; rules → shape fit)

| Attack | One chain | Three chains |
|---|---|---|
| Spike, 120 days of capital | 15.5% → 3.7% | 1.4% → 1.0% |
| Spike on all three chains at once, 120 days | — | 15.2% → 3.7% |
| Fakes copying the honest shape, slid 2.9% (inside the influence tolerance) | 1.7% → 1.8% | 1.4% → 1.0% |
| Same, slid 8% | 2.6% → 2.7% | 1.4% → 1.0% |
| Poisoning the learning period with a 25% bump | 1.2% → 1.2% | 1.4% → 1.1% |
| Poisoning, then a spike | 12.0% → 5.6% | 1.4% → 1.1% |
| Ratchet: half the shops convert at S, copying fakes slid 2.9% for 90 days, all three chains | — | 3.9% → 3.4% |
| Copying fakes + both of Jen's markets | 1.7% → 1.8% | 4.5% → 1.0% |

At 10,000 payments a day the shape fit is also ahead in every row except the copying attacks on one chain, where both are within noise (3–5%).

**A caution about these numbers.** In `kalman_sim.py`, where the attacker's influence is judged by his offset from the honest middle, the shape fit did worse than the rules against pushes on two or three chains at 1,000–10,000 payments a day (14–17% against 8%). In `shape_redteam.py`, where the influence rule compares the attacker's middle price with the honest middle price by the same statistic, the shape fit did better (9% against 16%). Which model of the influence rule is right matters, and is itself a question for you.

## Questions for round 2

1. **Fool the shape.** Find a distribution of fake prices that the shape fit reads as a large shift while it still keeps its influence (its middle price within 3% of the honest middle). Mixtures of several copies, asymmetric tails, or fakes that fill the gaps between price steps (sixths and whole coins) are all fair.
2. **Poison the learning.** Change what the chain learns during days 10–59 so that it misreads later, honest days. With relearning switched on, try slow poisoning over many months.
3. **Ratchet.** Use shops that convert at S to move the honest prices themselves, step by step.
4. **The relearning trade-off.** Without relearning, a wrong start bakes in a lasting bias of about 4–5%. With relearning, the shape can drift. Find the rate at which an attacker gains the most.
5. **The common level.** Pushes on all three chains at once remain undetectable from inside (proved in Lean). How far can you push the common level with the shape fit, at 1,000 and 10,000 payments a day?

---

# Round 3: your round-2 result, the fixes, and speeds per chain

## 11. What changed after round 2

**Your rotation attack is confirmed.** Rotating fake payments over prepared receiving accounts switches the influence rule off. Our reproduction (all three chains pushed together, 120 days of capital, influence defeated): 16.5% after 30 days and 32.9% after 60 days, the same as your 16.6% and 24.7%. With influence gone, the only limits are the capital threshold and the speed of the smoothing.

**Your spec flaws, and what we did:**

| Your point | Our verdict | Change |
|---|---|---|
| Influence by price level can't work across different goods | Valid (our spec had simplified the paper's rule) | 2.4 now compares each receiver's 30-day *change* with the median receiver's change |
| Block producers can hold coin-priced payments until they turn ordinary | Valid | 2.1: a coin-priced payment names the block of its S, valid for a day |
| Influence tracked per account can be rotated | Valid | New 2.6: the penalty also follows the coins, and only honest spending restores it |
| More money can weaken the attack | Partly: fakes far from the honest middle are trimmed away, so moderate offsets are best. We also saw a few cases where less money did slightly more damage; we have not explained them yet | Open |

**Effect of the coin penalty (2.6)**, rotation attack on all three chains, 30 days, 100,000 payments a day, Jen:

| Attacker's capital | Without coin penalty | With coin penalty |
|---|---|---|
| 12 days of value | 15.7% | 7.3% |
| 25 days | 16.5% | 13.3% |
| 40 days or more | 16.5% | 16.5–17.9% |

So the coin penalty helps against smaller attackers, but above about 25–40 days of capital the push is limited only by the speed of the smoothing.

**Speeds per chain from the metallic means (2.7, proposal).** The golden ratio 1.618, silver ratio 2.414 and bronze ratio 3.303 give speed factors relative to Ken: Jen 1.368, Ken 1.000, Yen 0.670. A factor scales the clip, the band, the anchor, and how fast the day window forgets (weights raised to the factor). Results at 100,000 payments a day:

| | Same speed: Jen / Ken / Yen | Metallic: Jen / Ken / Yen |
|---|---|---|
| Normal days, 95% within | 0.9% / 0.8% / 0.9% | 1.0% / 0.8% / 0.8% |
| Own metal +50% at once: days to follow within 5% | 62 / 64 / 64 | **18** / 64 / not within 100 |
| Gold +4% a month for 3 months: worst lag on Yen | 2.6% | 4.5% |
| Rotation attack on all three, 30 days | 16.5% / 16.6% / 16.7% | 20.0% / 19.6% / **10.5%** |
| Same, 60 days | 32.6% / 32.9% / 32.9% | 37.6% / 39.9% / **22.9%** |

Jen follows copper fast but is easier to push. Yen resists pushes much better but follows a sudden large gold move very slowly (still 20% short after 90 days), while it follows normal trends well. Ken is pushed a little more than before, because its median includes the faster Jen.

## 12. Questions for round 3

1. Break rule 2.6 (coin penalty). Can coins regain their multiplier without giving up their age, for example by agreeing payments between your own accounts?
2. Break the change-based influence rule 2.4, for example with a slow creep that stays under 3% per 30 days, or by moving the median receiver's change with many small accounts.
3. With metallic speeds, the fast chain (Jen) is the easiest to push. Can a push on Jen be carried to Ken and Yen through the median vote?
4. Find the speed factors that minimise the worst attack while still following a 50% move of each metal within 90 days.
5. Explain or exploit the cases where less capital did more damage.

New files: `metallic_sim.py` (same speed against metallic speeds, results in `metallic_results.txt`). `robust_sim.py` now has the options `coin_penalty`, `speeds` and `move_chain`.
