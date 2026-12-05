package zenpeg

import (
	"math"
	"math/big"
	"testing"
)

func testParams(m Metal) Params {
	p := Defaults(m)
	p.DayBlocks = 12 // short days keep the tests fast; every rule is per day
	return p
}

func TestLog2Pow2(t *testing.T) {
	for _, n := range []uint64{1, 2, 3, 6, 1000, 6_000_000, 1 << 40, 999_999_999_999} {
		got := Pow2Q32(Log2Q32(n))
		if d := math.Abs(float64(got)/float64(n) - 1); d > 1e-8 {
			t.Fatalf("2^log2(%d) = %d", n, got)
		}
	}
}

func TestCoinSixths(t *testing.T) {
	s := uint64(6_000_000)
	if k, ok := CoinSixths(3_000_000, s); !ok || k != 3 {
		t.Fatal("half a coin should be 3 sixths")
	}
	if _, ok := CoinSixths(3_000_001, s); ok {
		t.Fatal("an ordinary amount was read as coin-priced")
	}
	hits := 0
	e := NewEconomy(testParams(Bronze), 6e6)
	for i := 0; i < 200_000; i++ {
		a := uint64(1 + e.rand()*1e9)
		if _, ok := CoinSixths(a, s+i0(i)); ok {
			hits++
		}
	}
	if hits > 2 {
		t.Fatalf("%d random amounts landed on sixths", hits)
	}
}

func i0(i int) uint64 { return uint64(i%7) * 6 * 1000003 }

// A sum C spent every d days earns at most C/30 of weight per day, whatever d is.
func TestCoinDaysCapitalRate(t *testing.T) {
	p := testParams(Bronze)
	const C = 30_000_000
	days := uint64(120)
	for _, d := range []uint64{1, 3, 5, 10, 30, 60} {
		l := NewLedger(p)
		l.Credit("a", C, 0)
		total := new(big.Int)
		from, to := "a", "b"
		// first spend after d days, then every d days
		for h := d * p.DayBlocks; h <= days*p.DayBlocks; h += d * p.DayBlocks {
			w, err := l.Pay(from, to, C, h)
			if err != nil {
				t.Fatal(err)
			}
			total.Add(total, w)
			from, to = to, from
		}
		perDay := new(big.Float).Quo(new(big.Float).SetInt(total), big.NewFloat(float64(days)))
		f, _ := perDay.Float64()
		limit := float64(C) / 30
		if f > limit*1.0001 {
			t.Fatalf("d=%d: %.0f per day > C/30 = %.0f", d, f, limit)
		}
		if d == 1 && f != 0 {
			t.Fatalf("money younger than 3 days must not count")
		}
		t.Logf("spent every %2d days: %.3f x C/30 per day", d, f/limit)
	}
}

// Below 40% of the weight the attacker stays outside the middle; above, he moves it.
func TestTrimmedBreakingPoint(t *testing.T) {
	var est []ShopEst
	for i := 0; i < 100; i++ {
		v := int64(i-50) * Q32 / 1000 // honest ratios spread over +-5%
		est = append(est, ShopEst{Shop: shop(i), Log2: v, Weight: big.NewInt(1000), Raw: big.NewInt(1000)})
	}
	far := Q32 / 2 // attacker reports +41%
	for _, p := range []float64{0.10, 0.30, 0.39, 0.45, 0.60} {
		a := int64(100000 * p / (1 - p))
		e := append(append([]ShopEst{}, est...), ShopEst{Shop: "evil", Log2: far, Weight: big.NewInt(a), Raw: big.NewInt(a)})
		r, _ := TrimmedMiddle(e, 400, 600)
		inside := r <= 50*Q32/1000
		t.Logf("attacker share %.2f: reading %+.2f%%", p, (math.Exp2(float64(r)/float64(Q32))-1)*100)
		if p < 0.4 && !inside {
			t.Fatalf("share %.2f moved the reading outside the honest shops", p)
		}
		if p > 0.4 && inside {
			t.Fatalf("share %.2f should break the reading", p)
		}
	}
}

func TestNewShopWeighsNothing(t *testing.T) {
	h := NewHistory(90)
	est := []ShopEst{{Shop: "new", Log2: 0, Raw: big.NewInt(1e9), Weight: big.NewInt(1e9)}}
	h.Apply(est)
	if est[0].Weight.Sign() != 0 {
		t.Fatal("a shop with no history must weigh nothing")
	}
	for d := 0; d < 5; d++ {
		h.EndDay(map[string]*big.Int{"new": big.NewInt(100)})
	}
	est[0].Raw = big.NewInt(1e9)
	h.Apply(est)
	if est[0].Weight.Cmp(big.NewInt(100)) != 0 {
		t.Fatalf("cap should be the median day, got %s", est[0].Weight)
	}
}

func run(t *testing.T, e *Economy, c *Chain, days uint64, from, to uint64) (worst, last float64) {
	for h := uint64(0); h < days*c.P.DayBlocks; h++ {
		e.Block(c)
		d := c.Height / c.P.DayBlocks
		if d >= from && d < to {
			worst = math.Max(worst, math.Abs(e.Err(c)))
		}
	}
	return worst, e.Err(c)
}

func TestConvergesFromWrongStart(t *testing.T) {
	p := testParams(Bronze)
	e := NewEconomy(p, 6e6)
	c := NewChain(p, 9_000_000) // 50% too high
	e.Setup(c)
	_, last := run(t, e, c, 150, 0, 0)
	t.Logf("after 150 days S is %+.2f%% from the metal", last*100)
	if math.Abs(last) > 0.05 {
		t.Fatalf("did not converge: %+.2f%%", last*100)
	}
}

// One chain alone: the reading holds below 20 days of capital and breaks above.
func TestBreakingPointOneChain(t *testing.T) {
	for _, tc := range []struct {
		days float64
		max  float64
		min  float64
	}{{4, 0.03, 0}, {13, 0.05, 0}, {40, 1, 0.10}} {
		p := testParams(Bronze)
		e := NewEconomy(p, 6e6)
		e.AtkCapitalDays, e.AtkFrom, e.AtkTo = tc.days, 140, 200
		c := NewChain(p, 6_000_000)
		e.Setup(c)
		worst, _ := run(t, e, c, 205, 140, 200)
		t.Logf("capital %2.0f days: largest error during the attack %.2f%%", tc.days, worst*100)
		if worst > tc.max || worst < tc.min {
			t.Fatalf("capital %.0f days: error %.2f%% outside [%.0f%%, %.0f%%]", tc.days, worst*100, tc.min*100, tc.max*100)
		}
	}
}

// Three chains: Ken and Yen outvote an attack on Jen's own shops, and name it.
func TestThreeChainsOutvote(t *testing.T) {
	T := [3]float64{6e6, 4.2e6, 9.6e6}
	var ps [3]Params
	var es [3]*Economy
	var gs [3]uint64
	for m := 0; m < 3; m++ {
		ps[m] = testParams(Metal(m))
		es[m] = NewEconomy(ps[m], T[m])
		es[m].rng += uint64(m) * 7919
		gs[m] = uint64(T[m])
	}
	es[Bronze].AtkCapitalDays, es[Bronze].AtkFrom, es[Bronze].AtkTo = 40, 140, 200
	tri := NewTri(ps, gs)
	for m := 0; m < 3; m++ {
		es[m].Setup(tri.C[m])
	}
	deep := new(big.Int).Lsh(big.NewInt(1), 80)
	links := [3][]Source{
		{{Log2: lg(T[0] / T[1]), Volume: deep}},
		{{Log2: lg(T[1] / T[2]), Volume: deep}},
		{{Log2: lg(T[2] / T[0]), Volume: deep}},
	}
	worst, suspect := 0.0, false
	for h := uint64(0); h < 205*ps[0].DayBlocks; h++ {
		var pays [3][]Payment
		for m := 0; m < 3; m++ {
			pays[m] = es[m].Payments(tri.C[m])
		}
		tri.Block(pays, links)
		d := tri.C[0].Height / ps[0].DayBlocks
		if d >= 140 && d < 200 {
			worst = math.Max(worst, math.Abs(es[0].Err(tri.C[0])))
			suspect = suspect || tri.Last[Bronze].Suspect
		}
	}
	t.Logf("Jen under 40 days of capital with honest partners: largest error %.2f%%, flagged %v", worst*100, suspect)
	if worst > 0.03 {
		t.Fatalf("partners should outvote the attack, error %.2f%%", worst*100)
	}
	if !suspect {
		t.Fatal("the attack on Jen should be flagged")
	}
}

func lg(x float64) int64 { return int64(math.Round(math.Log2(x) * float64(Q32))) }

// A cheap fake source cannot outvote a deep order book when votes are weighted.
func TestWeightedVote(t *testing.T) {
	truth, fake := int64(0), lg(1.2)
	src := []Source{
		{Log2: truth, Volume: big.NewInt(1000)}, // order book, filled by arbitrageurs
		{Log2: fake, Volume: big.NewInt(30)},    // fake two-coin shops
		{Log2: fake, Volume: big.NewInt(15)},    // ratio implied by the fake shops
	}
	if v, _ := WeightedMedian(src); v != truth {
		t.Fatal("weighted vote followed the fake shops")
	}
	plain := []Source{{truth, big.NewInt(1)}, {fake, big.NewInt(1)}, {fake, big.NewInt(1)}}
	if v, _ := WeightedMedian(plain); v != fake {
		t.Fatal("a plain median should follow the majority of sources")
	}
}
