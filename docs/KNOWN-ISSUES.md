# Known issues and open questions

One list for the whole repository, so a reviewer does not spend time rediscovering what is already known. Items are grouped by how sure we are. If you find something that is not here, please open an issue (see [`../REVIEWING.md`](../REVIEWING.md)).

## A. Confirmed defects

None open.

### Fixed

**A.1 A malformed `mining.submit` crashed its Stratum connection thread and leaked a connection slot** (found and fixed 13 November 2026).

- **What it was:** `Stratum::serve` in `L2-cryptocurrencies/node/src/p2p.rs` passed the miner's `extranonce2` text to `seal::unhex`, which panicked on a non-hex character or an odd length. The connection's thread died, and the server's `active` counter was only decremented on a normal return, so each such submission used up one of the 256 connection slots for good. After 256 of them the Stratum port refused every new miner until the node restarted. Reproduced on the three-chain test network.
- **The fix:** `seal::unhex` now returns an error for malformed text (and no longer slices text by byte position); the server answers a bad share with an error and keeps the connection open; the slot is held by a guard (`Slot`) whose `drop` gives it back even if a connection thread panics. The reference miner (`seal::stratum_mine`) and the mining client got the same treatment, so a pool cannot crash a miner with a malformed job either.
- **Tests:** `seal::tests::malformed_hex_is_an_error_not_a_panic`, `seal::tests::the_reference_miner_refuses_a_malformed_job`, `p2p::tests::a_malformed_share_is_refused_and_does_not_cost_a_connection_slot`. The original attack (300 malformed submissions, then a new miner) was repeated against the fixed node: 300 error replies, no panic, and the new miner got its job.
- **What it does not cover:** other decoders have not been fuzzed (item B.7). This bug is an example of what fuzzing would find.

## B. Known and stated by the author (design limits of the test network)

These are documented in [`../L2-cryptocurrencies/node/docs/SECURITY-REVIEW.md`](../L2-cryptocurrencies/node/docs/SECURITY-REVIEW.md) and [`PROOFS-PLAN.md`](../L2-cryptocurrencies/node/docs/PROOFS-PLAN.md). In short:

1. **The Groth16 proving key comes from a single-party setup.** Whoever ran it could forge stamps. A public multi-party ceremony for the exact circuit is required before any real use.
2. **The test network runs on stand-in stamps** (`DevStamp`), which prove nothing. Safety then rests on every node replaying every block.
3. **The foreign payment proof of an order claim is checked by every node, not inside the circuit.**
4. **Some rules are left to the node by design** and are not in the circuits: key subgroup membership, key/address binding, the sign of y, uniqueness of a new address, distinct factory members.
5. **The transport is a home-made construction** (SHA-256 key stream, truncated SHA-256 MAC, Schnorr-authenticated ephemeral Diffie-Hellman). No forward secrecy for requests; the replay cache is in memory.
6. **The official rate can be pushed** by a trader with several accounts; it is a hint, not an oracle.
7. **No fuzzing yet** of any decoder (blocks, operations, terms, frames, snapshots).
8. **No outside audit** of circuits, consensus or cryptography.
9. **The container image and Kubernetes files were never built or run** by the author's build environment (syntax-checked only).
10. **Wallet key files are stored unencrypted.**

## C. Open design questions (research, not bugs)

1. **The peg.** Whether one electronic coin holds the value of one physical coin with no custodian and no price feed is the central claim of the project. The evidence so far is the simulations in [`../simulations`](../simulations) and the argument in the white paper (sections "The coin weight" and "Three currencies, six coins"). It has not been tested with real users or reviewed by economists.
2. **Physical coins.** Checking a coin by hand and making coins hard to counterfeit are open research ([`../L1-physical-coins`](../L1-physical-coins)).
3. **Prover speed.** The stamp takes about 3.7 minutes on 2 CPU cores; Jen's block time is 2.5 minutes. GPU timings are not measured yet ([`../L2-cryptocurrencies/groth16-wrap/BUILDER-GPU.md`](../L2-cryptocurrencies/groth16-wrap/BUILDER-GPU.md)).
4. **Economic attacks** not yet analysed in code: selfish mining, fee sniping, eclipse of a node at start-up (the seed list is trusted).

## D. Gaps in this repository

1. **`whitepaper/figs.py` cannot run as shipped.** It reads `whitepaper/data/series.json` and `whitepaper/data/launch.json`, which were never committed. The finished figures are in `whitepaper/figs/`, so the PDF builds; only regenerating figures is blocked.
2. **The Zen Protocol Specification** that code comments cite as `SPEC x.y` is not in the repository.
3. **The Go prototypes have no `go.mod`** and were not rebuilt (see their READMEs).
4. **Comments were written in one pass and need a second pair of eyes.** Every non-test function of the node now has a comment (527 were added in the clean-up). They were written from the code, by reading; a comment that disagrees with the code is a finding, and the code is what counts.
5. **Layer numbers differ between the repository and the white paper.** The repository counts physical coins as layer 1, the chains as layer 2 and channels as layer 3. The white paper's section titles call channels "L2" and Zen Net "L3". One of the two should change.
6. **Continuous integration is new and unproven.** `.github/workflows/ci.yml` was written for this layout but has not run on GitHub yet.

## E. Things worth a reviewer's time (unverified leads)

Places marked `REVIEW:` in the code. None is a known bug.

- `ec.rs`: the in-circuit gate (`eval_unfiltered_circuit`) must equal the native constraint function (`constraints`) term for term.
- `opcirc.rs`, `chancirc.rs`, `ordercirc.rs`, `factorycirc.rs`, `main.rs`: 28 uses of `BoolTarget::new_unsafe`. Each needs an argument that the value is already constrained to 0 or 1.
- `groth16.rs`: `Reader::take` adds a length read from the key file without an overflow check (the key file is local and trusted today).
- `transport.rs`: MACs are compared with `!=`, not in constant time.
- `seal.rs`: `body_root` hashes the stamp without a length prefix (the length is fixed elsewhere).
- `node.rs`, `locks.rs`, `p2p.rs`: the decoders named as fuzzing targets.
- `channel.rs`, `route.rs`: their local `unhex` ignores a final odd character instead of refusing it.
- `channel.rs`: `Chan::bal_b` is a plain subtraction (capacity minus side a minus point locks); check that no accepted state can make it underflow.
- `route.rs`: the onion uses the same home-made key stream and hash-as-MAC as the transport.
- `prover.rs`, `main.rs`: the FRI settings (`small_cfg`, `BN_RATE`, `BN_QUERIES`, `BN_POW`) set the soundness level of the outer proofs; the chosen numbers deserve a written justification.
- `api.rs`: `read_request` parses bytes from any local program or browser page.
