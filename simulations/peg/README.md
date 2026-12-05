# Peg simulations and proofs

The models and proofs behind *Zen: A Peer-to-Peer Electronic Peg System*. The consensus code itself is in [`L2-cryptocurrencies/prototypes/zen-peg-go`](../../L2-cryptocurrencies/prototypes/zen-peg-go) (reference model) and [`L2-cryptocurrencies/node/src/reading.rs`](../../L2-cryptocurrencies/node/src/reading.rs) (the node). An interactive version runs in the browser at [`docs/peg-simulator.html`](../../docs/peg-simulator.html).

Run any model with `python3 file.py` (needs numpy). Each `*_results.txt` file holds the output the paper quotes.

| File | What it tests | Paper |
|---|---|---|
| `robust_sim.py` | The shared harness: shops, customers, coin-days, readings and the smoothing rules. The other models import it. | 4–7 |
| `shopratio_sim.py` | Shop ratios against the pooled reading of the earlier design | 6, 11.1 |
| `shop_history_sim.py` | The 90-day history cap, the breaking point, and dependence on consistent prices and stable addresses | 7, 11.2–11.4 |
| `metallic_sim.py` | Metallic speeds: following a real change in the metal against resisting a push | 8.6, 11.5 |
| `zen_world_sim.py` | The complete system: metal coins with free printing, three chains, the built-in exchange, arbitrage, the weighted vote, hoarding and counterfeits | 8–9, 11.6 |
| `arbitrage_sim.py` | Theorems C and D: attack cost and survival probability under arbitrage | Appendix |
| `economy_sim.py` | The peg inside a small economy with saving and spending | Background |
| `redteam.py`, `RED-TEAM-CHALLENGE.md` | The attacks that an independent reviewer was asked to try, and the harness used to try them | 7 |
| `lean/` | Lean 4 proofs: the common push is invisible to chain data (`ZenPeg.lean`); the no-arbitrage band, the printing band, the digital anchor, and the attack-cost bound (`ZenArbitrage.lean`) | 8.7, 9, Appendix |

To check the proofs, install Lean 4.15.0 and run `lake build` in `lean/`. They use core Lean only, with integer fixed point.
