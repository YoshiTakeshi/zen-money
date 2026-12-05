// The reading of S: how the network learns, from its own payments, how many base units buy what one metal coin buys.
// Paper: "Zen: A Peer-to-Peer Electronic Peg System", sections 5 to 8 (whitepaper/Zen-peg-paper.md).
//
// Everything is integer arithmetic, so every node reads the same S.
//  - Coin-priced payment: the amount is a whole number of sixths of the S of one of the last RECENT_S blocks. Every other payment is ordinary.
//  - Coin-days: a counted payment weighs value x min(age, 30) / 30 (blockdata.rs: each gram counts once per rest period, nothing under 3 days).
//    Only payments paying at least the standard fee count.
//  - Shop ratios (section 6): payments are grouped by receiver. For each receiver that got both kinds of payment today,
//        r = 6 x median ordinary amount / median price in sixths
//    is its own estimate of S. Comparing each shop with itself cancels the goods: a bakery and a car dealer report the same S.
//  - Shop history (section 7.2): a shop weighs the coin-days paid to it today, capped at the median of its own daily weights over the last
//    HIST_DAYS days. A receiver with no recorded day weighs nothing, so a large shop cannot be opened on the day of an attack.
//  - Middle 20% (section 7.3): the shop ratios are sorted, the outer 40% of the weight on each side is set aside and the middle is averaged.
//    An attacker below 40% of the weight (20 days of the chain's honest coin-priced trade, since capital counts at most C/30 a day) cannot
//    move the reading beyond the spread of honest shops.
//  - Moving slowly (section 7.5): a day's reading is clipped to +-10% of the window; the window is Fibonacci groups of days (1, 2, 3, 5, 8, 13)
//    weighted 32, 16, 8, 4, 2, 1; the anchor follows the window by at most ANCHOR_UP / ANCHOR_DOWN a day times the chain's metallic speed;
//    S stays within +-10% of the anchor and is a multiple of 6.
//  - Metallic speeds (section 8.6): the anchor speed is scaled by the metallic mean of the chain's metal relative to silver:
//    Jen (bronze, 3.3028) x 1.368, Ken (silver, 2.4142) x 1, Yen (golden, 1.6180) x 0.670.
//  - Three chains (section 8): `day_value`, `through_partner` and `weighted_median` combine a chain's own reading with its readings through the
//    other two. They are not wired into block validity yet: that needs each chain's own reading in its headers (crosschain.rs) and the
//    order-book tape (market.rs) turned into coin ratios.
//
// Replaced: the two chain-wide histograms (ordinary vs Sen-priced) of the first reading, which mixed coffee with cars, and the per-receiver cap
// `cap_bp`, which the shop history replaces. `cap_bp` is still parsed and hashed into the network id for compatibility but has no effect.
use crate::blockdata::{BPD, Counted, weight};
use std::collections::BTreeMap;

const GROUPS: [usize; 6] = [1, 2, 3, 5, 8, 13];
const WINDOW_DAYS: usize = 32;
pub const RECENT_S: usize = 8;
/// days of history behind each shop's weight cap
pub const HIST_DAYS: usize = 90;
/// anchor speed per day at silver speed, in parts per million: 0.75% up, 0.74% down. Chosen from the simulation of README round 17
/// (BUILD-LOG.md); each chain scales it by its metallic speed.
pub const ANCHOR_UP_PPM: u128 = 7_500;
pub const ANCHOR_DOWN_PPM: u128 = 7_400;
/// the outer share of the weight set aside on each side, percent
const TRIM_PCT: u128 = 40;

/// metallic speed of a chain in parts per million of silver's: m(n) = (n + sqrt(n^2 + 4)) / 2, factor = m(n) / m(2).
/// Chain 1 = Yen (golden, n = 1), 2 = Ken (silver, n = 2), 3 = Jen (bronze, n = 3).
pub fn speed_ppm(chain: u8) -> u128 {
    match chain {
        1 => 670_212,
        2 => 1_000_000,
        _ => 1_368_054,
    }
}

#[derive(Clone, Debug)]
pub struct ReadParams {
    /// standard fee in thousandths of the amount (Jen 10 = 1%, Ken 4, Yen 1)
    pub std_fee_pm: u64,
    /// obsolete: the per-receiver cap of the first reading. Kept so old configuration files still parse; it has no effect.
    pub cap_bp: u64,
    /// a day needs at least this many counted payments on each side to give a reading
    pub min_obs: u64,
}
impl ReadParams {
    /// the reading parameters used on Jen: `std_fee_pm` 10, `min_obs` 100
    pub fn jen() -> Self {
        ReadParams {
            std_fee_pm: 10,
            cap_bp: 0,
            min_obs: 100,
        }
    }
}

/// one counted payment as the reading sees it
#[derive(Clone, Copy, Debug)]
pub struct Observed {
    pub c: Counted,
    pub pay: u64,
    pub fee: u64,
    pub to: u64,
}

/// one receiver's payments today
#[derive(Clone, Debug, Default, PartialEq)]
struct ShopDay {
    /// ordinary amounts, in base units
    ord: Vec<u64>,
    /// coin-priced prices, in sixths of a coin
    six: Vec<u64>,
    /// coin-days weight paid to the shop today
    w: u128,
}

/// the lower median of a list (sorted in place); None when empty
fn lower_median(v: &mut [u64]) -> Option<u64> {
    if v.is_empty() {
        return None;
    }
    v.sort_unstable();
    Some(v[(v.len() - 1) / 2])
}
fn lower_median_u128(v: &[u128]) -> u128 {
    if v.is_empty() {
        return 0;
    }
    let mut c = v.to_vec();
    c.sort_unstable();
    c[(c.len() - 1) / 2]
}

/// the weighted mean of the middle of the weight: shops sorted by ratio (then receiver), the outer `TRIM_PCT` percent of the total weight on each
/// side set aside. A shop that straddles an edge counts for the part of its weight inside. None when no weight remains.
fn trimmed_middle(est: &mut [(u64, u128, u64)]) -> Option<u64> {
    est.sort_unstable_by_key(|e| (e.0, e.2));
    let total: u128 = est.iter().map(|e| e.1).sum();
    if total == 0 {
        return None;
    }
    // bounds in units of weight x 100, so they are exact
    let (lo, hi) = (total * TRIM_PCT, total * (100 - TRIM_PCT));
    let (mut cum, mut num, mut den) = (0u128, 0u128, 0u128);
    for (r, w, _) in est.iter() {
        let next = cum + w * 100;
        let (a, b) = (cum.max(lo), next.min(hi));
        if b > a {
            num += (b - a) * *r as u128;
            den += b - a;
        }
        cum = next;
    }
    if den == 0 {
        return None;
    }
    Some((num / den).min(u64::MAX as u128) as u64)
}

#[derive(Clone, Debug)]
pub struct Reading {
    pub rp: ReadParams,
    /// the chain this reading belongs to (1 Yen, 2 Ken, 3 Jen): sets the metallic speed of the anchor
    pub chain: u8,
    pub s: u64,
    pub anchor: u64,
    today: BTreeMap<u64, ShopDay>,
    n_sen: u64,
    n_ord: u64,
    /// each receiver's daily weights, oldest first, at most HIST_DAYS
    hist: BTreeMap<u64, Vec<u128>>,
    /// S used by the last RECENT_S blocks, newest last
    recent: Vec<u64>,
    /// day readings, newest last (after the clip)
    pub days: Vec<u64>,
    pub days_read: u64,
    pub days_skipped: u64,
    /// the last day's own reading before the clip, and the capped weight behind it (for the three-chain vote)
    pub last_own: Option<(u64, u128)>,
}

impl Reading {
    /// a reading for `chain` that starts at S = anchor = `s0` (rounded down to a multiple of 6, at least 6), with no shops
    pub fn new(rp: ReadParams, s0: u64, chain: u8) -> Reading {
        let s0 = (s0 - s0 % 6).max(6); // S is a multiple of 6 so that a sixth of a coin is a whole number of base units
        Reading {
            rp,
            chain,
            s: s0,
            anchor: s0,
            today: BTreeMap::new(),
            n_sen: 0,
            n_ord: 0,
            hist: BTreeMap::new(),
            recent: vec![s0],
            days: vec![],
            days_read: 0,
            days_skipped: 0,
            last_own: None,
        }
    }

    /// everything the reading remembers, for a snapshot (maps in key order, so the bytes are the same for the same state)
    pub fn encode(&self, w: &mut crate::store::Wr) {
        w.u64(self.rp.std_fee_pm);
        w.u64(self.rp.cap_bp);
        w.u64(self.rp.min_obs);
        w.u8(self.chain);
        w.u64(self.s);
        w.u64(self.anchor);
        w.u64(self.today.len() as u64);
        for (k, d) in &self.today {
            w.u64(*k);
            for v in [&d.ord, &d.six] {
                w.u64(v.len() as u64);
                for x in v {
                    w.u64(*x);
                }
            }
            w.u128(d.w);
        }
        w.u64(self.n_sen);
        w.u64(self.n_ord);
        w.u64(self.hist.len() as u64);
        for (k, v) in &self.hist {
            w.u64(*k);
            w.u64(v.len() as u64);
            for x in v {
                w.u128(*x);
            }
        }
        w.u64(self.recent.len() as u64);
        for x in &self.recent {
            w.u64(*x);
        }
        w.u64(self.days.len() as u64);
        for x in &self.days {
            w.u64(*x);
        }
        w.u64(self.days_read);
        w.u64(self.days_skipped);
        match self.last_own {
            Some((r, wt)) => {
                w.u8(1);
                w.u64(r);
                w.u128(wt);
            }
            None => w.u8(0),
        }
    }
    /// read a reading back from a snapshot. A snapshot made with other reading parameters or for another chain is refused.
    pub fn decode(r: &mut crate::store::Rd, rp: &ReadParams, chain: u8) -> anyhow::Result<Reading> {
        if (r.u64()?, r.u64()?, r.u64()?) != (rp.std_fee_pm, rp.cap_bp, rp.min_obs) {
            anyhow::bail!("the snapshot was made with other reading parameters");
        }
        if r.u8()? != chain {
            anyhow::bail!("the snapshot's reading is for another chain");
        }
        let (s, anchor) = (r.u64()?, r.u64()?);
        let list = |r: &mut crate::store::Rd| -> anyhow::Result<Vec<u64>> {
            let n = r.count(8)?;
            (0..n).map(|_| r.u64()).collect()
        };
        let n = r.count(40)?;
        let mut today = BTreeMap::new();
        for _ in 0..n {
            let k = r.u64()?;
            let (ord, six) = (list(r)?, list(r)?);
            let w = r.u128()?;
            if today.insert(k, ShopDay { ord, six, w }).is_some() {
                anyhow::bail!("a shop twice in the snapshot");
            }
        }
        let (n_sen, n_ord) = (r.u64()?, r.u64()?);
        let n = r.count(16)?;
        let mut hist = BTreeMap::new();
        for _ in 0..n {
            let k = r.u64()?;
            let m = r.count(16)?;
            if m > HIST_DAYS {
                anyhow::bail!("shop history longer than {HIST_DAYS} days");
            }
            let v = (0..m)
                .map(|_| r.u128())
                .collect::<anyhow::Result<Vec<_>>>()?;
            if hist.insert(k, v).is_some() {
                anyhow::bail!("a shop history twice in the snapshot");
            }
        }
        let recent = list(r)?;
        let days = list(r)?;
        let (days_read, days_skipped) = (r.u64()?, r.u64()?);
        let last_own = match r.u8()? {
            0 => None,
            1 => Some((r.u64()?, r.u128()?)),
            _ => anyhow::bail!("bad flag"),
        };
        Ok(Reading {
            rp: rp.clone(),
            chain,
            s,
            anchor,
            today,
            n_sen,
            n_ord,
            hist,
            recent,
            days,
            days_read,
            days_skipped,
            last_own,
        })
    }
    /// n if `pay` is exactly n sixths of the S of one of the last blocks
    fn sixths(&self, pay: u64) -> Option<u64> {
        for s in self.recent.iter().rev() {
            if *s > 0 && (pay as u128 * 6) % *s as u128 == 0 {
                let n = (pay as u128 * 6 / *s as u128) as u64;
                if n >= 1 {
                    return Some(n);
                }
            }
        }
        None
    }
    /// count one payment toward the reading. It is ignored when its counted amount is zero, when its fee is below the standard rate
    /// (`std_fee_pm` per thousand of the payment) or when its coin-days weight is zero.
    pub fn observe(&mut self, o: &Observed) {
        if o.c.amt == 0 || o.fee as u128 * 1000 < o.pay as u128 * self.rp.std_fee_pm as u128 {
            return;
        }
        let w = weight(&o.c) as u128;
        if w == 0 {
            return;
        }
        let coin = self.sixths(o.pay);
        let d = self.today.entry(o.to).or_default();
        d.w += w;
        match coin {
            Some(n) => {
                d.six.push(n);
                self.n_sen += 1;
            }
            None => {
                d.ord.push(o.pay);
                self.n_ord += 1;
            }
        }
    }
    /// called after every block with the S that block used
    pub fn block_done(&mut self, s_used: u64) {
        self.recent.push(s_used);
        if self.recent.len() > RECENT_S {
            self.recent.remove(0);
        }
    }
    /// a shop's weight cap: the median of its recorded days (0 for a receiver with no history)
    fn cap(&self, shop: u64) -> u128 {
        self.hist.get(&shop).map_or(0, |v| lower_median_u128(v))
    }
    /// each shop with both kinds of payment today: (its ratio, its capped weight, the receiver)
    pub fn shop_ratios(&self) -> Vec<(u64, u128, u64)> {
        let mut out = vec![];
        for (k, d) in &self.today {
            let (mut ord, mut six) = (d.ord.clone(), d.six.clone());
            let (Some(o), Some(x)) = (lower_median(&mut ord), lower_median(&mut six)) else {
                continue;
            };
            if x == 0 {
                continue;
            }
            let r = (6 * o as u128 / x as u128).min(u64::MAX as u128) as u64;
            out.push((r, d.w.min(self.cap(*k)), *k));
        }
        out
    }
    /// today's own reading (the middle 20% of the weighted shop ratios) and the capped weight behind it, if both sides have enough payments
    pub fn day_reading(&self) -> Option<(u64, u128)> {
        if self.n_sen < self.rp.min_obs || self.n_ord < self.rp.min_obs {
            return None;
        }
        let mut est = self.shop_ratios();
        let total: u128 = est.iter().map(|e| e.1).sum();
        Some((trimmed_middle(&mut est)?, total))
    }
    /// the Fibonacci-weighted mean of the day readings
    pub fn window(&self) -> Option<u64> {
        if self.days.is_empty() {
            return None;
        }
        let (mut num, mut den, mut k) = (0u128, 0u128, 0usize);
        'o: for (g, n) in GROUPS.iter().enumerate() {
            for _ in 0..*n {
                if k >= self.days.len() {
                    break 'o;
                }
                let r = self.days[self.days.len() - 1 - k] as u128;
                let w = 32u128 >> g;
                num += r * w;
                den += w;
                k += 1;
            }
        }
        Some((num / den) as u64)
    }
    /// close the day: take today's reading, move the window, the anchor and S; record each shop's day in its history; start the next day
    pub fn end_day(&mut self) {
        let own = self.day_reading();
        self.last_own = own;
        if let Some((d, _)) = own {
            let p = self.window().unwrap_or(self.s); // before any reading, the genesis S
            let r = d.clamp(p - p / 10, p + p / 10);
            self.days.push(r);
            if self.days.len() > WINDOW_DAYS {
                self.days.remove(0);
            }
            let cand = self.window().unwrap();
            let sp = speed_ppm(self.chain);
            let a = self.anchor as u128;
            let up = (a * ANCHOR_UP_PPM * sp / 1_000_000_000_000).max(1);
            let down = (a * ANCHOR_DOWN_PPM * sp / 1_000_000_000_000).max(1);
            self.anchor = (cand as u128).clamp(a.saturating_sub(down), a + up).max(1) as u64;
            let s = cand.clamp(
                self.anchor - self.anchor / 10,
                self.anchor + self.anchor / 10,
            );
            self.s = (s - s % 6).max(6);
            self.days_read += 1;
        } else {
            self.days_skipped += 1;
        }
        // history: every known shop records today's raw weight (0 if silent); shops silent for HIST_DAYS days are forgotten
        let today = std::mem::take(&mut self.today);
        for k in today.keys() {
            self.hist.entry(*k).or_default();
        }
        self.hist.retain(|k, v| {
            v.push(today.get(k).map_or(0, |d| d.w));
            if v.len() > HIST_DAYS {
                v.remove(0);
            }
            !(v.len() == HIST_DAYS && v.iter().all(|x| *x == 0))
        });
        self.n_sen = 0;
        self.n_ord = 0;
    }
    /// true for the last block of a day (a day is BPD blocks)
    pub fn is_day_end(height: u64) -> bool {
        (height + 1) % BPD == 0
    }
}

// ---------------------------------------------------------------- three chains (paper, section 8)
// A chain's own reading is checked against its readings through the other two. A source of the coin ratio between chains c and d (the order
// book, shops that price in both metals, the ratio implied through the third metal) estimates L = S_c / S_d, given here in 2^-32 fixed point,
// with the aged volume behind it. The ratio is the volume-weighted median of its sources: a cheap source cannot outvote a deep order book
// where every false price is filled at a loss. The day value is the median of the three readings: one vote per chain, so an attacker who
// inflates one chain's own volume gains nothing. A partner reading uses the partner's OWN reading, never its published S.

/// the lower weighted median of (value, weight): the first value, in increasing order, at which the cumulative weight reaches half the total
pub fn weighted_median(v: &[(u128, u128)]) -> Option<u128> {
    let mut s: Vec<_> = v.iter().copied().filter(|x| x.1 > 0).collect();
    s.sort_unstable();
    let total: u128 = s.iter().map(|x| x.1).sum();
    let mut acc = 0u128;
    for (x, w) in s {
        acc += w;
        if acc * 2 >= total {
            return Some(x);
        }
    }
    None
}

/// chain c's reading through partner d: d's own reading times the coin ratio L = S_c / S_d (2^-32 fixed point) from its sources
pub fn through_partner(own_d: u64, sources: &[(u128, u128)]) -> Option<u64> {
    let l = weighted_median(sources)?;
    Some(((own_d as u128 * l) >> 32).min(u64::MAX as u128) as u64)
}

/// the day value of a chain from its own reading and its readings through its two partners: the median of three, the mean of two,
/// or the one available
pub fn day_value(own: Option<u64>, via: [Option<u64>; 2]) -> Option<u64> {
    let mut v: Vec<u64> = [own, via[0], via[1]].into_iter().flatten().collect();
    v.sort_unstable();
    match v.len() {
        0 => None,
        1 => Some(v[0]),
        2 => Some(((v[0] as u128 + v[1] as u128) / 2) as u64),
        _ => Some(v[1]),
    }
}

/// true when both readings through partners differ from the own reading by more than `bp` ten-thousandths: the chain is being pushed
pub fn suspect(own: u64, via: [u64; 2], bp: u64) -> bool {
    via.iter()
        .all(|v| (*v as i128 - own as i128).unsigned_abs() * 10_000 > own as u128 * bp as u128)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn obs(pay: u64, to: u64) -> Observed {
        Observed {
            c: Counted { amt: pay, age: 30 },
            pay,
            fee: (pay * 10 + 999) / 1000,
            to,
        }
    }
    fn rp() -> ReadParams {
        ReadParams {
            std_fee_pm: 10,
            cap_bp: 0,
            min_obs: 5,
        }
    }
    /// small deterministic generator, so the tests are the same everywhere
    struct Rng(u64);
    impl Rng {
        fn next(&mut self) -> u64 {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            self.0
        }
    }
    /// one day of honest trade: `shops` shops (receivers 0..shops), each selling goods of its own price level. A shop prices in coins from the
    /// metal coin (true value `true_s` base units per coin), with a fixed bias of up to +-2% per shop; ordinary payments are the same goods in
    /// base units. Each shop gets `per` payments of each kind.
    fn honest_day(r: &mut Reading, true_s: u64, shops: u64, per: u64, rng: &mut Rng) {
        for k in 0..shops {
            let level = 6 + (k * 7) % 60; // the shop's goods cost 1 to 11 coins
            let bias = 1000 + (k * 13) % 41 - 20; // per thousand
            for _ in 0..per {
                let g = level + rng.next() % 3; // a few items around the shop's level, in sixths
                let coin_six = g;
                let ord = g * true_s / 6 * bias / 1000 + 1 + rng.next() % 5;
                r.observe(&obs(coin_six * (r.s / 6), k));
                r.observe(&obs(ord, k));
            }
        }
    }
    fn close(r: &mut Reading) {
        r.end_day();
        let s = r.s;
        r.recent = vec![s];
    }
    #[test]
    fn coin_priced_amounts_are_recognised() {
        let r = Reading::new(rp(), 6_000, 3);
        assert_eq!(r.sixths(3_000), Some(3));
        assert_eq!(r.sixths(3_001), None);
    }
    #[test]
    fn a_new_shop_weighs_nothing_until_it_has_a_history() {
        let mut r = Reading::new(rp(), 12_000, 3);
        let mut g = Rng(7);
        honest_day(&mut r, 12_000, 20, 4, &mut g);
        assert!(r.day_reading().is_none(), "no shop has a history yet");
        close(&mut r);
        assert_eq!((r.days_read, r.days_skipped), (0, 1));
        honest_day(&mut r, 12_000, 20, 4, &mut g);
        assert!(
            r.day_reading().is_some(),
            "after one recorded day the shops count"
        );
    }
    #[test]
    fn reads_the_ratio_shop_by_shop() {
        let mut r = Reading::new(rp(), 12_000, 3);
        let mut g = Rng(11);
        honest_day(&mut r, 18_000, 40, 6, &mut g);
        close(&mut r);
        honest_day(&mut r, 18_000, 40, 6, &mut g);
        let (d, _) = r.day_reading().unwrap();
        assert!((d as f64 / 18_000.0 - 1.0).abs() < 0.02, "reading {d}");
    }
    /// shops of very different price levels do not disturb the reading: only each shop's own two prices are compared
    #[test]
    fn goods_of_different_prices_cancel_out() {
        let mut r = Reading::new(rp(), 6_000, 3);
        for day in 0..2 {
            for k in 0..30u64 {
                let level = 6u64 << (k % 12); // from 1 coin to 2048 coins
                for _ in 0..3 {
                    r.observe(&obs(level * (r.s / 6), k));
                    r.observe(&obs(level * 6_000 / 6 + 1, k));
                }
            }
            if day == 0 {
                close(&mut r);
            }
        }
        let (d, _) = r.day_reading().unwrap();
        assert!((d as f64 / 6_000.0 - 1.0).abs() < 0.01, "reading {d}");
    }
    /// below 40% of the weight an attacker cannot take the reading outside the honest shops; above it he can
    #[test]
    fn the_breaking_point_is_forty_percent_of_the_weight() {
        for (share_pct, should_break) in [(30u128, false), (36, false), (45, true), (60, true)] {
            let mut r = Reading::new(rp(), 12_000, 3);
            let mut g = Rng(5);
            let mut pairs = 0u64;
            for day in 0..3 {
                honest_day(&mut r, 12_000, 40, 6, &mut g);
                if day == 0 {
                    // the attacker's weight is set from the honest weight: share / (1 - share) of it, over 8 shops
                    let honest: u128 = r.today.values().map(|d| d.w).sum();
                    let atk = honest * share_pct / (100 - share_pct);
                    pairs = (atk / 8 / 24_000) as u64; // one coin-priced payment of 1 coin + one ordinary of about 1 coin per pair
                }
                // his shops build a history at the honest ratio, then report +50% on the last day
                let ord = if day == 2 { 18_000 } else { 12_000 };
                for j in 0..8u64 {
                    for _ in 0..pairs {
                        r.observe(&obs(6 * (r.s / 6), 1000 + j));
                        r.observe(&obs(ord + 1, 1000 + j));
                    }
                }
                if day < 2 {
                    close(&mut r);
                }
            }
            let (d, _) = r.day_reading().unwrap();
            let moved = d as f64 / 12_000.0 - 1.0;
            println!(
                "attacker share {share_pct}%: reading {:+.1}%",
                moved * 100.0
            );
            if should_break {
                assert!(moved > 0.05, "share {share_pct}%: {moved}");
            } else {
                assert!(moved < 0.03, "share {share_pct}%: {moved}");
            }
        }
    }
    /// an attacker who opens big shops on the day of the attack is ignored: they have no history
    #[test]
    fn fresh_shops_cannot_push() {
        let mut r = Reading::new(rp(), 12_000, 3);
        let mut g = Rng(9);
        honest_day(&mut r, 12_000, 30, 4, &mut g);
        close(&mut r);
        honest_day(&mut r, 12_000, 30, 4, &mut g);
        for j in 0..8u64 {
            for _ in 0..500 {
                r.observe(&obs(6 * (r.s / 6), 2000 + j));
                r.observe(&obs(24_000 + 1, 2000 + j));
            }
        }
        let (d, _) = r.day_reading().unwrap();
        assert!((d as f64 / 12_000.0 - 1.0).abs() < 0.02, "reading {d}");
    }
    #[test]
    fn follows_slowly_within_the_band_at_its_metallic_speed() {
        let mut moved = vec![];
        for chain in [1u8, 2, 3] {
            let mut r = Reading::new(rp(), 12_000, chain);
            let mut g = Rng(3);
            let mut last = r.anchor;
            for day in 0..60 {
                honest_day(&mut r, 24_000, 30, 4, &mut g);
                close(&mut r);
                let lim = 1.0 + 0.0075 * speed_ppm(chain) as f64 / 1e6;
                assert!(
                    r.anchor as f64 <= last as f64 * lim + 1.0,
                    "chain {chain} day {day}"
                );
                assert!(
                    (r.s as f64) <= r.anchor as f64 * 1.1 + 6.0
                        && (r.s as f64) >= r.anchor as f64 * 0.9 - 6.0,
                    "band"
                );
                last = r.anchor;
            }
            moved.push(r.s);
        }
        println!(
            "S after 60 days, true value 2x: Yen {}, Ken {}, Jen {}",
            moved[0], moved[1], moved[2]
        );
        assert!(
            moved[0] < moved[1] && moved[1] < moved[2],
            "Jen follows fastest, Yen slowest"
        );
    }
    #[test]
    fn snapshot_round_trip() {
        let mut r = Reading::new(rp(), 12_000, 2);
        let mut g = Rng(1);
        honest_day(&mut r, 13_000, 10, 3, &mut g);
        close(&mut r);
        honest_day(&mut r, 13_000, 10, 3, &mut g);
        let mut w = crate::store::Wr::new();
        r.encode(&mut w);
        let mut rd = crate::store::Rd::new(&w.0);
        let back = Reading::decode(&mut rd, &rp(), 2).unwrap();
        let mut w2 = crate::store::Wr::new();
        back.encode(&mut w2);
        assert_eq!(w.0, w2.0);
        let mut rd = crate::store::Rd::new(&w.0);
        assert!(
            Reading::decode(&mut rd, &rp(), 3).is_err(),
            "another chain's reading is refused"
        );
    }
    #[test]
    fn partners_outvote_a_pushed_chain_and_name_it() {
        let one = 1u128 << 32;
        // Jen's own reading pushed +30%; Ken and Yen read Jen correctly through deep order books
        let (truth, pushed) = (12_000u64, 15_600u64);
        let via_ken = through_partner(8_400, &[(one * 12_000 / 8_400, 1_000_000)]).unwrap();
        let via_yen = through_partner(19_200, &[(one * 12_000 / 19_200, 1_000_000)]).unwrap();
        let v = day_value(Some(pushed), [Some(via_ken), Some(via_yen)]).unwrap();
        assert!((v as f64 / truth as f64 - 1.0).abs() < 0.001, "{v}");
        assert!(suspect(pushed, [via_ken, via_yen], 300));
        assert!(!suspect(truth, [via_ken, via_yen], 300));
    }
    #[test]
    fn a_cheap_source_cannot_outvote_a_deep_order_book() {
        let one = 1u128 << 32;
        let fake = one * 12 / 10;
        let src = [(one, 1_000), (fake, 30), (fake, 15)];
        assert_eq!(weighted_median(&src), Some(one));
        let plain = [(one, 1), (fake, 1), (fake, 1)];
        assert_eq!(
            weighted_median(&plain),
            Some(fake),
            "counted equally, the fake sources would win"
        );
    }
}
