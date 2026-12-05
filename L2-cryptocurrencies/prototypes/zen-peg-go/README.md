# zen-peg-go: the Zen peg

This package is the peg of the paper *Zen: A Peer-to-Peer Electronic Peg System*, written as consensus code.
It answers one question at every block: how many base units buy what one metal coin buys (the coin weight **S**), using only the chain's own payments.

It is the reference model of the reading in `node/src/reading.rs` (Rust, the node) and replaces the pooled reading in `jen0-go-devnet/peg.go`, which compared all ordinary payments with all coin-priced payments across the whole chain. The paper explains why that fails (Section 6). It also drops the receiver-influence rule, which an attacker defeats by rotating accounts or holding a fixed wrong level (Section 7).

The package uses only the Go standard library. Every consensus value is an integer: logarithms are log2 in Q32.32 fixed point and weights are big integers, so every node computes the same S. Every limit is a ratio; the only absolute numbers are block counts.

## Run it

```bash
go test ./... -v                 # the rules, one test each, plus attack scenarios
go run ./cmd/pegsim              # one chain: attacker capital 0, 4, 13, 20, 40 days
go run ./cmd/pegsim -tri         # three chains: an attack on Jen is outvoted
go run ./cmd/pegsim -capital 13 -alpha 0.5 -sigma 0.06
```

## The rules, file by file

| Paper | Rule | File |
|---|---|---|
| 5 | **Coin-priced payment**: an exact whole number of sixths of the S of a block the payment names, within the last day. S is kept a multiple of 6 so every sixth is exact. | `coinprice.go` |
| 7.1 | **Coin-days**: `w = amount × min(age, 30 days) / 30 days`, zero under 3 days. An account's age is the value-weighted average height its money was received. Capital C earns at most C/30 a day, however often it is spent. | `coindays.go` |
| 6 | **Shop ratio**: for each receiving address with both kinds of payment in the day, `median ordinary amount / median coin price`, in log2. | `reading.go` |
| 7.2 | **Shop history**: a shop weighs at most the median of its own last 90 daily weights. A new address weighs nothing. | `history.go` |
| 7.3 | **Middle 20%**: shop ratios sorted, the outer 40% of the weight on each side set aside, the middle averaged. | `reading.go` |
| 7.5, 8.6 | **Moving slowly**: clip a day's reading to ±10% of the window; window over Fibonacci groups of days (1, 2, 3, 5, 8, 13); anchor moves at most 2.9% a day × the metallic speed factor (Jen 1.368, Ken 1, Yen 0.670); S within ±10% of the anchor. | `smooth.go`, `params.go` |
| 8 | **Three chains**: reading through a partner = partner's own reading + log2 of the coin ratio. The ratio is the volume-weighted median of its sources (order book, two-coin shops, implied through the third metal). The day value is the median of the three readings, and a chain is flagged when both partner readings disagree with its own. | `vote.go` |
| | **Engine**: block by block, sliding day, end-of-day history. | `engine.go` |
| | **Test economy** (not consensus): shops, customers, an attacker with prepared shops. | `economy.go` |

## What the tests show

Simulation with 80 shops, about 1,800 payments a day, 80% of shops pricing from the metal coin, and a 4% spread between shops. The attack runs for 60 days with prepared shops.

| Attacker capital (days of honest coin-priced trade) | One chain: largest error | Three chains, honest partners |
|---|---|---|
| 0 (normal days) | 2.1% | 2.1% |
| 4 | 2.1% | |
| 13 | 4.1% | |
| 20 | 6.0% | |
| 40 | 13.5% | 2.1%, and Jen is flagged |

Other results:

- The breaking point appears where the paper predicts it, at 40% of the weight, which is 20 days of capital (`TestTrimmedBreakingPoint`).
- Coin-days give exactly C/30 a day for any spending rhythm between 3 and 30 days, nothing under 3 days, and less above 30 (`TestCoinDaysCapitalRate`).
- Starting 50% too high, S settles within 0.4% of the metal in 150 days (`TestConvergesFromWrongStart`).

## What is not here yet

- **Wiring into a node.** The package takes payments and returns S. A node must also check that a coin-priced payment's named block is in the last day, store S in each block header, and reject blocks whose S differs.
- **The order book and two-coin shops as sources.** `vote.go` takes their estimates as `Source` values with volumes. Turning the built-in exchange's trades and two-coin shops' payments into those sources is the node's job.
- **Each chain at its own block time.** `Tri` steps the three chains together. On a real network each chain uses its partners' latest own readings.
- **Private shop tags.** Grouping by address needs stable addresses. A zero-knowledge version, where payments prove a hidden but stable shop tag, is future work.
