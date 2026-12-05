# Zen: A Peer-to-Peer Electronic Peg System

Justus L. Ludovic · Draft, Nov 18, 2026

## Abstract

Bitcoin removed the need to trust a third party with the ownership of money. It did not address the value of the unit, which it leaves to the market. Every existing method of holding a digital coin at a stable value relies on arbitrage to correct deviations, but each still trusts a party to supply the reference value: a custodian holding a reserve, or an oracle reporting a price. We propose a system in which the reference itself requires no trust. The reference is a metal coin of fixed weight that anyone may produce, melt and verify, which bounds its value by the value of its metal. Each of three metals has a digital counterpart on its own blockchain. The chain determines the value of its unit from its own payments, by comparing, within each shop, payments priced in exact fractions of a coin with ordinary payments. Payments are weighted by the age of their funds and by the history of the receiving shop, and only the middle of the shop estimates is used, so that moving the reading requires more than twenty days of the chain's honest coin-priced trade. The three chains read one another through a built-in exchange, which identifies an attack on any one of them. A simultaneous push on all three cannot be detected from chain data, but it separates the digital coins from their metal coins, and the separation is a profit for anyone who closes it. Every attack we consider opens such a gap, and the cost of holding one open grows with the trade on the link. Nothing is locked, lent or charged interest.

## Terms

| Term | Meaning |
| --- | --- |
| Metal coin | A piece of metal of fixed weight, produced by anyone: Ren, 4 g of gold; Ten, 3 g of silver; Sen, 2 g of copper. It has no issuer, serial number or registry. |
| Digital coin | The counterpart of a metal coin on its own chain: Golden Yen, Silver Ken, Bronze Jen. One digital coin is meant to buy what one metal coin buys. |
| Base unit | The smallest amount a chain records, like a satoshi. Balances are kept in base units. |
| Coin weight (S) | The number of base units in one digital coin, determined by the network and written in every block. |
| Coin-priced payment | A payment of an exact multiple of S/6, naming the recent block whose S it used. |
| Ordinary payment | Any other payment. |
| Shop ratio | For one receiving address: its median ordinary payment divided by its median coin-priced price. |
| Round trip (c) | The cost of moving value between two markets and back: a swap, a trade, transport, verification. |

## 1. The double-spending problem

A digital coin is a string of data, and data can be copied at no cost. Any electronic payment system must therefore prevent the same coin from being spent more than once. Before 2008, every practical solution relied on a trusted third party that kept the ledger of ownership and rejected conflicting payments \[1\].

Nakamoto removed this party by making the ledger public \[1\]. Transactions are broadcast to all participants and grouped into blocks. Each block contains the hash of its predecessor, so the blocks form a chain in which no earlier record can be changed without changing every later one. The right to add a block is given to whoever first solves a computational puzzle (proof of work). Participants accept the longest valid chain, which is the chain with the most work behind it. When two transactions spend the same coin, only the one recorded first is valid.

The security of the scheme rests on one assumption: honest participants control the majority of the computing power. Under this assumption, Nakamoto showed that the probability of an attacker replacing the honest chain decreases exponentially with the number of blocks written after a transaction \[1\]. Moreover, an attacker who has such power earns more by following the rules than by undermining a system whose currency he holds. Bitcoin does not make attacks impossible. It makes them improbable and unprofitable.

Bitcoin thus resolved trust in ownership without a central party. It did not address the value of the unit, which it leaves entirely to the market. The purchasing power of bitcoin has varied by more than thirty percent within a single month on many occasions, which limits its use as a unit of account.

## 2. Existing approaches to a stable value

Several mechanisms have been proposed to hold a digital coin at a fixed value against an external reference. They share one feature: each relies on arbitrage to correct deviations from the target. They differ in how the target itself is known.

**2.1 Custodial reserves.** An issuer holds a reserve asset, such as fiat currency or gold, and issues one token for each unit held. Tokens may be redeemed for the asset. When the token trades below par, arbitrageurs buy it and redeem it; when it trades above, they deposit the asset and issue new tokens. The peg is tight as long as redemption is reliable. The system, however, places full trust in the custodian, who can freeze holdings, mismanage or misreport the reserve, or be compelled by an authority to stop redemptions.

**2.2 Collateral and price oracles.** Decentralized designs such as DAI replace the custodian with collateral locked in smart contracts \[8\]. To decide when collateral must be liquidated, the contract requires the market price of the collateral, which it obtains from an oracle. The custodian is removed, but the oracle becomes the point of trust: a wrong or manipulated report is executed by the contract as if it were true. These systems also require locked capital and charge stability fees comparable to interest.

**2.3 Order books and inter-market arbitrage.** On exchanges, buyers and sellers post orders in an order book. When the same asset trades at different prices in two markets, a trader buys in the cheaper and sells in the dearer, and this trade moves both prices toward each other. Within the bounds set by transaction costs, the law of one price holds. The mechanism requires no trusted party. It equalizes prices across markets but does not determine their level: if every market drifts together, arbitrage offers no correction.

**2.4 Automated market makers.** Liquidity pools replace the order book with a reserve of two assets and a pricing function, commonly a constant product of the two reserves \[9\]. Deviations from external prices are corrected by arbitrageurs, who trade against the pool until its price matches other markets. The pool therefore learns the reference price from outside. The correction is paid for by liquidity providers, whose losses to arbitrageurs grow with the volatility of the assets \[10\].

**2.5 Algorithmic pegs.** Some designs hold no reserve and defend the peg by issuing or burning a second token. Such systems depend on continued confidence in that second token. The run on Iron Finance in 2021 and the collapse of TerraUSD in May 2022, which lost its peg within days, show the instability of this approach under stress \[6\]\[7\].

**2.6 Synthesis.** Every working peg relies on arbitrage, and arbitrage requires no trust. What every peg still trusts is the reference: a custodian who holds the asset, or an oracle who reports its price. Arbitrage keeps markets consistent with one another. It cannot, by itself, say what the value should be. The question this paper addresses is therefore not how to maintain a peg, but whether the reference itself can be obtained without a trusted party.

## 3. Requirements for a peg without a trusted reference

Section 2 showed that arbitrage can maintain a peg without trust, provided that a reference value exists. We now ask what such a reference must satisfy if no party is to be trusted. We identify two requirements.

**Requirement 1: a public anchor.** The reference must be an object that anyone can hold, examine and verify without relying on an issuer. If a single party controls its supply or attests to its value, that party becomes the trusted reference again, as in Section 2.1.

**Requirement 2: an internal reading.** The blockchain must be able to determine the value of its unit relative to the anchor from its own data. If the value must be reported from outside, the reporter becomes the trusted reference, as in Section 2.2.

The two requirements must also be linked. Without such a link, the anchor and the chain could drift apart without consequence. The link must be economic rather than contractual: a deviation between the anchor and the digital unit must create a profit for anyone who corrects it, so that arbitrage closes the gap as it does between markets in Section 2.3.

Sections 4 to 9 construct a system that satisfies these requirements. Section 4 defines the anchor. Sections 5 to 7 define the reading. Sections 8 and 9 show how the anchor and the reading are held together by arbitrage.

## 4. An anchor without a mint

Historically, metal coins served as a public anchor. Their value derived from their weight and composition, both of which could be checked by the person receiving them. The weakness was the mint: the authority that struck the coins could reduce their weight or debase their metal, and holders had to trust it.

We remove the mint. A metal coin in Zen is a piece of metal of fixed weight and composition, with no issuer, serial number or registry. Three coins are defined:

| Coin | Metal | Weight |
| --- | --- | --- |
| Ren | gold | 4 g |
| Ten | silver | 3 g |
| Sen | copper | 2 g |

Each is produced in pieces of 1/6, 1/2, 1, 2, 6, 12, 60, 120 and 360 coins, each piece weighing that many times the unit weight. Anyone may produce coins from metal or melt them back into metal. A coin is accepted on the basis of its measurable properties, weight and metal, and not of its origin.

This choice has a direct consequence for the coin's value. Let m be the market value of the metal in one coin, k\_print the cost of producing a coin from metal, and k\_melt the loss incurred when melting a coin back to metal. If a coin's value p exceeds m + k\_print, producing new coins is profitable, and the added supply lowers p. If p falls below m − k\_melt, melting coins is profitable, and the reduced supply raises p. In equilibrium:

> **m − k\_melt ≤ p ≤ m + k\_print**

The value of the coin is therefore bounded by the value of its metal, without any party guaranteeing it. A shortage of coins, whether natural or caused by hoarding, is answered by new production. An excess is answered by melting. The free-production rule turns the absence of a mint from a risk into a source of stability.

The metal coin satisfies Requirement 1. It is held and verified by its user, and no party controls its supply. It remains, however, a physical object. A blockchain cannot observe it, weigh it or know what it buys. The next question is how the chain can learn, from its own records, how many of its units are worth one metal coin.

## 5. Making prices visible to the chain

Each metal coin has a digital counterpart, recorded on its own blockchain: Golden Yen for Ren, Silver Ken for Ten, and Bronze Jen for Sen. We describe the pair Sen and Jen; the same rules apply to the other two.

A chain records balances in indivisible base units, as Bitcoin records satoshis. Bitcoin fixes one coin at 100,000,000 satoshis. Zen does not fix this number. One Jen equals S base units, where S, the coin weight, is determined by the network and written in every block. The aim of the system is that one Jen buys what one Sen buys. Since balances are held in base units, a change in S changes the value of a balance expressed in Jen, much as the dollar value of a bitcoin balance changes with the exchange rate.

To determine S, the chain must observe what one metal coin buys. It cannot observe goods or metal. It can only observe payments. The question is whether some payments carry information about the metal coin.

They do. Consider a shop that sets its prices in metal coins: "a loaf of bread costs half a Sen." The price is chosen by looking at the metal coin and what it buys, not at any exchange rate. When a customer pays this shop digitally, the amount is a simple fraction of one Jen. We define a coin-priced payment as a payment whose amount is an exact integer multiple of S\_b/6, where S\_b is the coin weight written in a block b that the payment names, and b lies within the previous day. Every other payment is ordinary.

The distinction requires no declaration from the shop and no external data. It is a property of the amount itself. An ordinary payment, converted from a price in base units or another currency, almost never falls on an exact multiple of S\_b/6. For S of the order of six million base units, the probability that an arbitrary amount does so is about one in a million per candidate block. In a test with 200,000 random amounts, none did. Because the payment names its block and the amount is fixed by the payer, a block producer cannot reclassify a payment after the fact.

A coin-priced payment is thus a mark that costs nothing to produce and is almost never produced by accident. It states that its payer and receiver priced the exchange in metal coins.

## 6. Comparing within a shop

The mark tells the chain which payments were priced in coins. It does not yet tell the chain what a coin is worth in base units. For that, coin-priced payments must be compared with ordinary ones.

A first approach compares them across the whole chain: the typical ordinary payment divided by the typical coin-priced price. This fails in practice. Payments buy very different things, from a coffee to a car, and nothing ensures that the two kinds of payment buy the same mix of goods. The spread of prices across goods is far larger than the signal sought, and a small change in what people buy moves the result more than a real change in the value of the coin.

The solution is to compare the two kinds of payment within the same shop. A shop that accepts both kinds of payment sells the same goods from the same price list. If an item is priced at q coins and at P base units, and the shop prices consistently, then

> **P = q × T**

where T is the true number of base units that buys what one metal coin buys. The item cancels out of the ratio P/q, whatever it is. A bakery and a car dealer report the same T, even though their goods differ by several orders of magnitude.

The chain does not know which items were bought, so it uses typical values. For each receiving address i that received both kinds of payment during the day, the shop ratio is

> **r(i) = median ordinary payment received by i (base units) ÷ median coin-priced payment received by i (coins)**

Each r(i) is an independent estimate of T. The day's reading R is the middle of these estimates: the shop ratios are sorted, and the central part of the distribution is averaged, so that a few unusual shops have no effect. The construction of this middle, and the weight each shop receives, are specified in Section 7.

The reading is computed from public data only: amounts, addresses and the coin weights already written in earlier blocks. Every node computes the same value, so the reading can be part of consensus, and a block that writes a different S is invalid. This satisfies Requirement 2.

One problem remains. Any person can open addresses, act as both shop and customer, and send payments to himself. If the chain listens to shops, it must decide how much to listen to each, and how to prevent invented shops from deciding the result.

## 7. Weighting shops against invented ones

No protocol can tell one person who controls many addresses from many independent people \[3\]. An attacker can open addresses, act as shop and customer, and pay himself coin-priced and ordinary amounts chosen to shift the reading. The system therefore does not try to forbid such payments. Instead, it limits how much any payment can count, using only what the chain records. Three rules do this.

**7.1 Only rested money counts.** Each payment is weighted by its value and by the time its funds have been held, its coin-days \[4\]:

> **w = v × min(d, 30) ÷ 30, and w = 0 if d < 3**

where v is the value of the payment and d the number of days since the funds were last received. Spending funds resets their age. A customer paying with wages earned weeks ago counts in full. Funds that were just received, borrowed or passed in a loop count for nothing.

The rule bounds the influence of capital independently of how it is used. A sum C spent every d days, with d between 3 and 30, earns a weight of C × d/30 each time, which is C/30 per day whatever d is. Spending faster does not help. Spending slower than every 30 days earns no more. Capital C can contribute at most C/30 of weight per day. The attacker cannot multiply his influence by reusing the same funds. He can only increase it by holding more.

**7.2 Shops need a history.** A shop's weight in the reading is the total coin-days paid to it during the day, capped at the median of its own daily weight over the previous 90 days. A new address therefore starts with no weight and gains it only by receiving rested payments day after day. An attacker cannot create a large shop on the day of the attack. He must operate it for months beforehand, paying fees throughout.

**7.3 Only the middle is heard.** The shop ratios r(i) are sorted, each with its weight W(i). The outer 40% of the total weight on each side is discarded, and the remaining 20% is averaged:

> **R = Σ W(i) × r(i) ÷ Σ W(i), summed over the shops in the central 20% of the weight**

A shop reporting an extreme ratio falls outside the centre and has no effect.

**7.4 The breaking point.** These rules together determine how much an attacker needs. Let V be the daily weight of honest shops and C the attacker's capital. By 7.1 his daily weight is at most C/30, so his share of the total is

> **p = (C/30) ÷ (V + C/30)**

As long as p < 0.4, his shops cannot all fall inside the central 20%: they can only push the honest shops toward one side of it, and the reading remains an average of honest ratios. The reading can move, at most, within the spread of honest shop ratios. The breaking point is reached when p = 0.4, that is when

> **C = 20 × V**

The attacker must hold more than twenty days of the chain's honest coin-priced trade, prepared through shops with months of history, to move the reading beyond the spread of honest shops. Since V grows with the number of payments, so does this amount.

**7.5 Moving slowly.** A single day's reading may still be noisy, and the attacker may target several days. The published coin weight S therefore follows the readings slowly. Daily readings enter a window in which recent days weigh most and no single day decides. A reading may differ from the window by at most 10%. A slow anchor follows S by at most a fixed fraction per day, and S must remain within 10% of the anchor. All of these limits are ratios rather than amounts, so they apply equally to a small chain and a large one. Contracts and salaries written in coins use the 30-day average of S, so that a temporary distortion yields almost no gain.

**7.6 What one chain cannot see.** These rules make it expensive to push the reading away from the honest shops. They do not protect against an error the honest shops share. If every shop converts its prices at the chain's own S instead of looking at the metal coin, the reading reports S back to itself and stops following the metal. And an attacker who succeeds in moving S slowly will find honest shops adjusting their prices to the new level, after which nothing in the chain's data disagrees with him. A single chain, looking only at itself, cannot tell a true change in the value of copper from a successful attack.

This is why Zen uses three metals.

## 8. Three metals

A single chain cannot tell whether its reading reflects the metal or an attack, because it has nothing to compare itself with. Zen therefore runs three chains, one for each metal, and lets each read the others. This section shows how they are linked, and why three is the smallest number that works.

**8.1 A built-in exchange.** Each pair of chains is connected by an order book that is part of the protocol. Any wallet may act as a maker, posting an order such as "1 Ken for 212 Jen", or as a taker, filling one. Traders set these ratios from what the metal coins trade for: how many copper coins buy one silver coin. The day's trades between Jen and Ken give a coin ratio ρ(Jen/Ken), in Jen per Ken.

**8.2 Reading through a partner.** If Ken's own reading is correct and the coin ratio reflects the metals, Jen can deduce its own coin weight without looking at its own payments:

> **Jen's reading through Ken = Ken's reading from its own shops × ρ(Jen/Ken)**

In the same way, Jen obtains a reading through Yen. Jen thus has three independent estimates of its coin weight: from its own shops, through Ken, and through Yen.

The cross readings use each partner's reading from its own payments, not its published coin weight. The published weight already depends on the other chains. Using it would let an error pass from one chain to the next and return, so that the three chains could hold one another away from the metal. Using each chain's own payments keeps the three estimates independent.

**8.3 A second source for each ratio.** Shops that price in two metals, for example "half a Sen, or one sixth of a Ten", state a coin ratio directly in their price lists. Their payments give a second estimate of ρ(Jen/Ken), independent of the exchange. Each partner reading therefore has two sources: the order book and the two-coin shops.

**8.4 Weighting the votes.** The day value of Jen combines all these estimates. A plain median treats every source as equal, which is unsafe: a source that is cheap to fake, such as a small number of two-coin shops, would have the same vote as a deep order book in which every false price is filled at a loss. Each estimate is therefore weighted by the honest volume behind it, its aged trade, and the day value is the weighted median:

> **R(Jen) = the estimate at which the cumulative volume, in sorted order, first reaches half of the total volume**

In simulation, an attacker who placed false ratios on both of Jen's order books and also faked two-coin shops moved Jen by 17.9% under a plain median, and by 0.2% under the weighted median, with arbitrage active on the exchange (Section 11).

**8.5 Why three.** Write the error of each chain's own reading as x(Jen), x(Ken), x(Yen), and the error of each exchange ratio as e(Jen/Ken), e(Ken/Yen), e(Yen/Jen). With one chain, there is no ratio to compare: x(Jen) cannot be observed. With two chains, there is one ratio, and a deviation of Jen's reading through Ken from its own reading could come from x(Jen), from x(Ken) or from e(Jen/Ken). Nothing distinguishes them. With three chains, an attack on Jen's own payments shifts x(Jen) alone. Both of Jen's cross readings disagree with its own reading, while the Ken–Yen comparison remains consistent. The attacked chain, and the channel of the attack, can be identified. To move Jen's day value, the attacker must now win a majority of the weighted vote: fake shops on Jen, and false ratios on the order books, where honest traders fill his orders at a profit.

Every node computes all readings from public data. Any wallet can therefore display which chain is under pressure and through which channel.

**8.6 Different speeds.** The three chains also differ in how fast their coin weight may move. The anchor speed of Section 7.5 is scaled by the metallic means that give each coin its name: the bronze mean 3.303, the silver mean 2.414 and the golden mean 1.618. Taking silver as one, Jen's anchor moves 1.368 times as fast and Yen's 0.670 times as fast. Jen, used for daily purchases, follows a real change in copper within weeks. Yen, used for saving, moves slowly and is the most costly to push. One consequence is that an attacker cannot push the three chains at the same pace. Any common push leaves visible differences between them.

**8.7 The remaining blind spot.** One attack still escapes the chains. Suppose an attacker shifts all three chains' own readings by the same proportion δ, with every exchange ratio left correct. Every cross reading then shifts by δ as well, every comparison is consistent, and the weighted vote agrees with the attacker. No rule computed from the chains' data can distinguish this from a real, simultaneous change in the value of gold, silver and copper. Different speeds make such a push harder to coordinate, but do not make it detectable in principle. The proof is given in the appendix.

The chains alone cannot close this gap. Something outside the chains must.

## 9. The physical coin as the final reference

Section 8 ended with an attack the chains cannot detect: a common push on all three. This section shows that the metal coins detect it, and correct it, without any rule written in the chains. It also shows why the metal coins alone are not enough, and why Zen needs both forms of each coin.

**9.1 Two forms of one unit.** In Zen, Sen and Jen are not two assets with a rate between them. They are two forms of the same unit, and both are meant to buy the same thing. A shop that prices in coins asks "half a coin" and accepts either form. A person can hold either form and exchange one for the other with anyone who has the opposite need, at a market or at a swap point. No party promises to redeem one for the other, and none is needed.

**9.2 A gap is a profit.** Let p(Sen) be what one Sen buys and p(Jen) what one Jen buys, and let c be the cost of a round trip between the two forms: the swap, its fee, the time and the verification of the metal. Suppose the common push of Section 8.7 makes Jen buy less than Sen. Then a holder of Jen exchanges it for Sen at any rate between the two values, and both sides gain. A shop that accepts both at par receives Jen and loses on every sale until it adjusts its prices. In the opposite case, the flows reverse. As long as

> **| log p(Jen) − log p(Sen) | > c**

someone profits by moving value from the dearer form to the cheaper one, and each such trade narrows the gap. In equilibrium the two forms differ by at most the cost of moving between them. This is Theorem A of the appendix, applied to one link.

**9.3 The full chain of bounds.** Section 4 bounded the metal coin by its metal. Section 9.2 bounds the digital coin by the metal coin. Combined, these give:

> **m − k\_melt − c ≤ p(Jen) ≤ m + k\_print + c**

This is Theorem B′, proved in Lean 4. It holds whatever the readings say. A push on all three chains moves the readings, but not the metal and not the bounds. Once the push exceeds the costs, it opens a gap that pays whoever closes it. The common push, invisible to the chains, is visible to anyone holding a coin.

**9.4 How the correction reaches the reading.** The arbitrage of 9.2 acts on prices, and prices feed the reading. Shops that set their coin prices from the metal coin keep asking half a coin for bread, whatever S says. If S has been pushed, their ordinary prices in base units no longer match their coin prices at the published S, and their shop ratios report the true value. Let α be the share of counted shops that price from the metal coin, and x = log(S/T) the error of the published weight. The remaining shops convert at S and report the error back unchanged. To first order:

> **x(next reading) ≈ (1 − α) × x(today)**

Each reading reduces the error by the share of shops that look at the metal. As long as α > 0, the error decays. Arbitrage, in turn, gives shops a reason to look at the metal: a shop that prices wrongly against the metal coin loses money on every sale in the cheaper form.

**9.5 Why both forms are needed.** Each form covers what the other cannot see. The metal coin is a reference that no one controls. But it cannot measure itself, it cannot move across the world at the speed of a payment, and it cannot record its own trade. The digital coin moves instantly and records every payment, which lets the network read its value and detect attacks on one chain. But it cannot see a common push, because all its references are other chains. Together, the digital side detects and resists every attack except the common push, and the physical side bounds the common push.

No rule computed from the chains could close the blind spot of Section 8.7. It is closed instead by the cost of being wrong, paid in metal, to whoever notices first.

## 10. The peg

We can now state what Zen claims. Like Nakamoto's result, the claim is not that attacks are impossible. It is that, under stated assumptions, an attack costs more than it can gain, its cost grows with the use of the system, and its chance of lasting falls quickly with time.

**10.1 Assumptions.**

- **A1, honest weight.** Within any 30-day period, honest shops hold more than 60% of the counted weight of Section 7.
- **A2, metal pricing.** A positive share α of counted shops set their coin prices from the metal coin.
- **A3, open arbitrage.** Anyone can trade on the order books between the chains and exchange metal and digital coins in small amounts, and some participants hold capital to do so.
- **A4, open production.** Metal can be bought, and anyone may produce or melt coins.
- **A5, verifiable coins.** The weight and metal of a coin can be checked at low cost, so that a debased coin is refused.

**10.2 Statement.** Let V be the daily honest coin-priced weight of a chain, σ the spread of honest shop ratios, m the value of the metal in one coin, k\_print and k\_melt the costs of producing and melting, and c the round-trip cost of an arbitrage link. Under A1–A5:

1. **Precision.** Without attack, the error of the reading decreases with the number of counted shops n, roughly as σ/√n, and the published weight converges to the metal value at rate (1 − α) per reading.
2. **Breaking point.** An attacker with capital C holds a share p = (C/30) ÷ (V + C/30) of the daily weight. While C < 20 × V, the reading stays within the range of honest shop ratios, and its displacement is bounded by a quantity of order σ that depends only on p.
3. **Anchor.** Whatever the readings, the value of each digital coin satisfies m − k\_melt − c ≤ p(digital) ≤ m + k\_print + c.
4. **Cost.** If arbitrage volume on a link grows with the excess gap, at depth D, an attacker who holds a gap of at least Δ > c for T days loses at least T × D × (Δ − c)², and every unit he loses is earned by those who close the gap.
5. **Duration.** If arbitrageurs arrive at a rate proportional to the profit available, λ × (Δ − c), the probability that a gap of Δ survives n days is e^(−λ n (Δ − c)).

Parts 3 and 4 are machine-checked in Lean 4. Part 5 is a probability calculation confirmed by simulation. Parts 1 and 2 follow from the construction of Sections 6 and 7 and agree with simulation within the precision reported in Section 11.

**10.3 In words.** The value of a Zen coin is held by three layers. The reading keeps the digital coin at the price set by honest shops, and moving it requires more than twenty days of the chain's honest trade. The three chains identify an attack on any one of them. The metal coins bound the attack the chains cannot see. Beyond these layers, every attack opens a gap: between a digital coin and its metal coin, between two chains, or between two places. Every gap is a profit for whoever closes it, and that profit is paid by the attacker.

**10.4 Comparison with Bitcoin.**

|  | Bitcoin | Zen |
| --- | --- | --- |
| What is protected | who owns a coin | what a coin is worth |
| Honest assumption | majority of computing power | more than 60% of counted trade weight |
| Attacker must hold | more than half the hash rate | more than 20 days of honest coin-priced trade |
| Grows with | mining invested | trade on the chain |
| Chance of a lasting attack | falls exponentially with blocks | falls exponentially with days |
| Who pays for an attack | the attacker, in electricity | the attacker, to those who correct him |

Bitcoin made a double spend require a majority of the world's computing power. Zen makes a false price require a majority of the honest trade, and then pays its correction to anyone who notices.

## 11. Results

We simulated the system described in Sections 4 to 9: three chains, their shops and customers, the order books between them, the metal coins with free production and melting, and arbitrageurs on every link. Every payment is drawn individually. The simulation advances one day at a time and computes the reading, the weighted vote and the published coin weight exactly as specified. It is a model of the rules, not of a running network. The code is public \[11\].

Attackers' capital is expressed in days of the chain's honest coin-priced trade, C/V. Section 7.4 showed that this is the quantity that determines his share, independently of the size of the chain.

**11.1 Precision grows with use.** Error of the reading on normal days, as the bound within which 95% of days fall:

| Payments per day | Reading across the whole chain | Shop ratios (Section 6) |
| --- | --- | --- |
| 10,000 | 2.6% | 0.7% |
| 100,000 | 1.2% | 0.1% |

Comparing payments within each shop rather than across the chain reduces the error by a factor of four to ten. A tenfold increase in payments reduces it further, as more shops enter the reading.

**11.2 The breaking point.** Largest displacement of Jen's coin weight under a push held for 60 days, with shops weighted by history (Section 7.2):

| Attacker's capital | Share p | 10,000 / day | 100,000 / day | Whole-chain reading, 100,000 / day |
| --- | --- | --- | --- | --- |
| 4 days | 0.12 | 1.2% | 0.6% | 15.0% |
| 8 days | 0.21 | 1.8% | 1.3% | 28.1% |
| 13 days | 0.30 | 2.6% | 2.3% | 37.6% |
| 20 days | 0.40 | 5.6% | 5.5% | 41.1% |
| 40 days | 0.57 | 16.8% | 16.6% | 41.4% |

Below 20 days of capital, the displacement remains small and no day deviates by more than 10%. Between 20 and 40 days, it triples. This is the breaking point C = 20 × V predicted in Section 7.4. The results are almost identical at both sizes, as expected, since every limit is a ratio. In absolute terms, the capital required grows in proportion to the trade of the chain.

**11.3 The formula against the simulation.** Taking a spread of honest shop ratios of σ = 4%, and assuming the shop ratios spread like a normal distribution, the bound of Section 10.2(2) predicts:

| Capital | Predicted | Simulated |
| --- | --- | --- |
| 4 days | 0.7% | 0.6% |
| 8 days | 1.3% | 1.3% |
| 13 days | 2.3% | 2.3% |
| 20 days | 4.4% | 5.5% |

The agreement is close below the breaking point and weakens at it, where the normal approximation no longer holds.

**11.4 Dependence on shops.** The breaking point assumes that shops price consistently and keep stable addresses. With 20 days of capital, at 100,000 payments per day:

| Condition | Displacement |
| --- | --- |
| Shops' two prices differ by 3% | 5.9% |
| differ by 10% | 12.3% |
| differ by 20% | 21.9% |
| 30% of shops use a new address for each payment | 26.5% |
| 60% of shops use a new address for each payment | 42.1% |

A larger spread σ widens the band, as the formula predicts. Shops that cannot be grouped do not count, which reduces V and therefore the capital required.

**11.5 Metallic speeds.** Each chain at 100,000 payments per day:

|  | Jen | Ken | Yen |
| --- | --- | --- | --- |
| Error on normal days | 1.0% | 0.8% | 0.8% |
| Days to follow a real 50% rise of its metal within 5% | 18 | 64 | beyond the period simulated |
| Common push on all three, 30 days | 20.0% | 19.6% | 10.5% |

Jen follows copper quickly; Yen resists most. The common push still moves the chains, as Section 8.7 established. Its unequal effect across the three chains makes it visible, and Section 11.6 shows how the metal coins bound it.

**11.6 The complete system.** Gap between each digital coin and its metal coin, with an arbitrage round-trip cost of 3%:

| Attack | Largest gap | Back under 2% |
| --- | --- | --- |
| False shops on Jen | 0.4% | at once |
| False ratios on both of Jen's order books | 0.2% | at once |
| the same, without arbitrage | 18.0% | 38 days after |
| the same, with faked two-coin shops, plain median | 17.9% | 39 days after |
| the same, with faked two-coin shops, weighted median | 0.2% | at once |
| Hoarding Ten, with free production | 6.1% | 67 days after |
| Hoarding Ten, without production | 8.2% | 101 days after |
| Counterfeit Ten in circulation | 6.3% | at once |

Three observations follow. First, arbitrage removes attacks on the order books entirely: an attacker who loses forty days of trade value on false ratios moves nothing while traders are active. Second, adding a source of information can make the system weaker unless sources are weighted by the trade behind them: the plain median let cheap, faked two-coin shops undo the protection of the exchange. Third, attacks on the metal move the metal coin itself. Hoarding raised the value of Ten by 23% with free production and by 43% without it. In both cases the digital coin followed the metal coin rather than separating from it, which is the intended behaviour: the digital coin is anchored to the metal coin, whatever happens to the metal coin.

## 12. Limits

**Counterfeits pass through.** The digital coin follows the metal coin. If debased coins circulate unchecked, both forms lose value together. The system depends on cheap and common means to verify weight and metal (assumption A5).

**Shops must look at the metal.** If most shops set coin prices by converting at the published S, then α approaches zero and the reading reports itself (Section 9.4).

**Consistent prices and stable addresses.** Shop ratios assume that a shop asks the same for an item in both forms of payment, and that its payments can be grouped. Section 11.4 shows how quickly the protection weakens when either fails. Stable addresses conflict with privacy; a method that groups payments without revealing them is an open problem.

**Arbitrage must remain possible.** Parts 3 to 5 of Section 10.2 require open order books, swaps between metal and digital coins, and access to metal. Where any of these is restricted, the corresponding band widens by the added cost.

**Speed against resistance.** A chain that follows its metal quickly can be pushed more quickly. The metallic speeds choose a point between the two; they do not remove the trade-off.

**The start.** A young chain has few shops and a thin exchange. Its readings are noisy, it settles slowly and V is small, so the capital required to attack it is small. Jen begins alone, before its partners exist. Its coin weight should not be used for contracts until the chain has grown.

**Metal, not goods.** Zen holds the value of metal, not of a basket of goods. Its purchasing power moves with the metal markets.

**Models, not observations.** The theorems hold under their assumptions. The numbers in Section 11 come from models with simple shops and traders. They do not include attacks prepared over years, collusion among block producers, or real human behaviour.

## 13. Conclusion

We began with an observation about existing pegs. Every one of them is held by arbitrage, which needs no trust, and every one of them trusts a party to supply the reference that arbitrage follows. We asked whether the reference itself could be made trustless, and found that it requires two things: an anchor that anyone can hold and verify, and a reading that the chain makes from its own data.

The anchor is a metal coin without a mint. Because anyone may produce or melt it, its value is bounded by its metal. The reading comes from shops that price in those coins. Their payments carry a mark the chain can recognize, and comparing each shop's two kinds of payment cancels the goods and leaves the value of the coin. Weighting by rested money, shop history and the middle of the estimates makes the reading resistant to invented shops: moving it requires more than twenty days of the chain's honest trade. Three metals, linked by a built-in exchange, identify an attack on any one chain. The one attack the chains cannot see, a common push on all three, separates the digital coins from the metal coins, and the separation pays whoever closes it.

The result has the same form as Nakamoto's. Bitcoin does not prevent a double spend; it makes one require a majority of the computing power and makes its success improbable. Zen does not prevent a false price; it makes one require a majority of the honest trade, bounds it by the metal, and makes everyone who corrects it richer by the amount the attacker loses. Nothing in the system is locked, lent or charged interest. Its security grows with its use.

We have not found a prior design that reads a coin's value from its own payments inside consensus. The closest relatives read prices from payments outside consensus \[2\], round reported prices to resist small manipulation \[5\], or defend a peg by minting a second token \[6\]\[7\]. The blockchain, its mining and its scaling are described separately; the peg does not depend on them.

## Appendix: why attacks pay the defenders

Bitcoin does not prove that nobody will attack. It proves that, while honest miners hold the majority, an attack costs more than it can gain, and that its chance of success falls exponentially. Zen's claim has the same form: every attack on the money opens a price gap, every gap is a profit for whoever closes it, and the cost of holding a gap open grows with the trade around it. The theorems below state this precisely. A, B, B' and C are machine-checked in Lean 4 (file `ZenArbitrage.lean`); D is a probability calculation, checked by simulation (`arbitrage_sim.py`).

**The picture.** Every place where the unit lives is a node: physical Sen in one city, physical Sen in another, digital Jen, the Jen–Ken order book, the shops of a region. Between two nodes, a round trip (a swap, transport, verification, fees, time) costs c. At each node, the unit has a value in goods, p.

**Theorem A (no-arbitrage band).** If no single link offers a profit beyond its round-trip cost, then any two nodes joined by a chain of links differ by at most the chain's total cost:

> **|log p(n) − log p(m)| ≤ cheapest total round-trip cost from n to m**

This covers physical against digital coins, one metal against another through the exchange, one city against another, and goods sold physically against goods sold digitally. A bigger gap is a sure profit, and taking it closes the gap.

**Theorem B (free printing anchors the level).** Because anyone may print or melt coins, if neither is profitable, a physical coin's value lies between its melt value and its printing cost:

> **metal value − melting loss ≤ coin value ≤ metal value + printing cost**

**Theorem B' (the physical coins close the gap the chain cannot see).** A push on all three digital coins at once leaves every reading consistent, and no rule computed from chain data can detect it (proved in `ZenPeg.lean`). But if swapping physical for digital coins at par is not profitable beyond the swap cost, then

> **metal value − melting loss − swap cost ≤ digital coin value ≤ metal value + printing cost + swap cost**

So the physical coins bound exactly the attack the digital side is blind to. This is why Zen is both physical and digital.

**Theorem C (an attack costs more the more trade there is).** Suppose that when a gap exceeds its cost, arbitrage volume grows with the excess: volume = D × (gap − c), where D is the depth of trade on that link. Everything the attacker loses on those trades, the arbitrageurs earn. Holding a gap of at least Δ for T days then costs the attacker at least

> **T × D × (Δ − c)²**

linear in time and in trade depth, quadratic in the gap beyond cost. Ten times the trade means ten times the minimum cost. The simulation confirms the bound while arbitrage capacity keeps growing with the gap. Once every arbitrageur is already trading, the loss is still at least capacity × gap per day, linear rather than quadratic.

**Theorem D (the chance that an attack survives).** If arbitrageurs arrive at random, at a rate λ × (Δ − c) that grows with the profit available, and the first one with enough capital closes the gap, then

> **P(the gap survives n days) = e^(−λ n (Δ − c))**

An attacker with a budget can pay off more arrivals, but each costs him; the attack then survives only while fewer than budget / (capital × (Δ − c)) arbitrageurs have come, a Poisson count that also falls off fast. In the example of `arbitrage_sim.py` (gap 10%, cost 3%), an attacker with two days of the link's volume survives three days with probability 1.4%, and seven days with essentially none.

**What the theorems assume.** As Bitcoin assumes an honest majority of mining power, these results assume:

1. anyone can trade on every link, and some people have capital to do it;
2. physical coins can be checked cheaply, so a debased coin is refused;
3. swap points between physical and digital coins exist and are trusted for small amounts;
4. metal can be bought to print coins.

Where an assumption weakens, the corresponding band widens, which tells the ecosystem exactly what it must provide.

**Local crises, goods and services.** A local crisis, such as coins scarce in one city or a local panic, makes the unit worth more there than elsewhere. By Theorem A, that gap cannot exceed the cost of bringing value there. Digital coins make that cost almost zero for money, so local money shortages close quickly; physical coins follow at transport cost. Goods obey the same law with their own transport costs: digital services nearly equalise everywhere, heavy goods less so. Zen does not remove those costs, but one common unit makes every gap visible and cheap to trade on.

## References

1. S. Nakamoto, [Bitcoin: A Peer-to-Peer Electronic Cash System](https://bitcoin.org/bitcoin.pdf), 2008.
2. UTXOracle, described in [Bitcoin Magazine](https://bitcoinmagazine.com/technical/utxoracle-model-could-bring-use-cases-to-bitcoin).
3. J. Douceur, [The Sybil Attack](https://www.microsoft.com/en-us/research/publication/the-sybil-attack/), 2002.
4. S. King and S. Nadal, [PPCoin: Peer-to-Peer Crypto-Currency with Proof-of-Stake](https://raw.githubusercontent.com/papers-we-love/papers-we-love/refs/heads/main/digital_currency/peercoin.pdf), 2012.
5. V. Buterin, [SchellingCoin: A Minimal-Trust Universal Data Feed](https://blog.ethereum.org/2014/03/28/schellingcoin-a-minimal-trust-universal-data-feed), 2014.
6. [Iron Finance bank run explained](https://finematics.com/bank-run-in-defi-iron-finance-explained/), Finematics.
7. J. Liu, I. Makarov and A. Schoar, [Anatomy of a Run: The Terra Luna Crash](https://www.nber.org/papers/w31160), NBER w31160, 2023.
8. MakerDAO, [The Maker Protocol: MakerDAO's Multi-Collateral Dai (MCD) System](https://makerdao.com/en/whitepaper/), 2020.
9. H. Adams, N. Zinsmeister and D. Robinson, [Uniswap v2 Core](https://docs.uniswap.org/whitepaper.pdf), 2020.
10. J. Milionis, C. Moallemi, T. Roughgarden and A. L. Zhang, [Automated Market Making and Loss-Versus-Rebalancing](https://arxiv.org/abs/2208.06046), 2022.
11. Zen code and simulations, [github.com/YoshiTakeshi/Zen-money](https://github.com/YoshiTakeshi/Zen-money).
