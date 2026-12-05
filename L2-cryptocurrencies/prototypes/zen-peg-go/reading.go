package zenpeg

import (
	"math/big"
	"sort"
)

// The reading (paper, sections 6 and 7.3).
//
// For each receiving address i that received both kinds of payment in the day:
//
//	r(i) = median ordinary payment (base units) / median coin-priced price (coins)
//
// computed in log2. Each shop carries a weight W(i), the coin-days paid to it
// in the day, capped at its own 90-day median (history.go). The shop ratios
// are sorted, the outer 40% of the total weight on each side is set aside,
// and the middle 20% is averaged:
//
//	R = sum W(i) r(i) / sum W(i)   over the central 20% of the weight
//
// A shop that straddles the edge of the centre counts for the part of its
// weight that lies inside it.

// Obs is one counted payment, as the reading sees it.
type Obs struct {
	Shop   string
	Coin   bool     // coin-priced payment
	Log2   int64    // log2 of the amount (ordinary) or of the price in coins (coin-priced)
	Weight *big.Int // coin-days weight
}

// ShopEst is one shop's estimate for the day.
type ShopEst struct {
	Shop   string
	Log2   int64    // log2 of its ratio, base units per coin
	Weight *big.Int // after the history cap
	Raw    *big.Int // before the cap
}

// lowerMedian returns the lower median of xs (sorted in place).
func lowerMedian(xs []int64) int64 {
	sort.Slice(xs, func(a, b int) bool { return xs[a] < xs[b] })
	return xs[(len(xs)-1)/2]
}

// ShopRatios groups a day of observations by shop and returns each shop's
// ratio and raw weight. Shops with only one kind of payment do not count.
func ShopRatios(day []Obs) []ShopEst {
	type acc struct {
		ord, coin []int64
		w         *big.Int
	}
	m := map[string]*acc{}
	for _, o := range day {
		a := m[o.Shop]
		if a == nil {
			a = &acc{w: new(big.Int)}
			m[o.Shop] = a
		}
		if o.Coin {
			a.coin = append(a.coin, o.Log2)
		} else {
			a.ord = append(a.ord, o.Log2)
		}
		a.w.Add(a.w, o.Weight)
	}
	var out []ShopEst
	for shop, a := range m {
		if len(a.ord) == 0 || len(a.coin) == 0 || a.w.Sign() == 0 {
			continue
		}
		out = append(out, ShopEst{Shop: shop, Log2: lowerMedian(a.ord) - lowerMedian(a.coin), Weight: new(big.Int).Set(a.w), Raw: a.w})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Shop < out[j].Shop })
	return out
}

// TrimmedMiddle averages the central [lo, hi] permille of the total weight.
// ok is false when no weight remains.
func TrimmedMiddle(est []ShopEst, loPermille, hiPermille int64) (int64, bool) {
	s := make([]ShopEst, 0, len(est))
	for _, e := range est {
		if e.Weight.Sign() > 0 {
			s = append(s, e)
		}
	}
	if len(s) == 0 {
		return 0, false
	}
	sort.Slice(s, func(i, j int) bool {
		if s[i].Log2 != s[j].Log2 {
			return s[i].Log2 < s[j].Log2
		}
		return s[i].Shop < s[j].Shop
	})
	// work in units of weight x 1000 so the bounds are exact integers
	total := new(big.Int)
	for _, e := range s {
		total.Add(total, e.Weight)
	}
	k := big.NewInt(1000)
	lo := new(big.Int).Mul(total, big.NewInt(loPermille))
	hi := new(big.Int).Mul(total, big.NewInt(hiPermille))
	acc, num, den := new(big.Int), new(big.Int), new(big.Int)
	for _, e := range s {
		a := new(big.Int).Set(acc)
		acc.Add(acc, new(big.Int).Mul(e.Weight, k))
		from, to := maxBig(a, lo), minBig(acc, hi)
		if to.Cmp(from) > 0 {
			o := new(big.Int).Sub(to, from)
			num.Add(num, new(big.Int).Mul(o, big.NewInt(e.Log2)))
			den.Add(den, o)
		}
	}
	if den.Sign() == 0 {
		return 0, false
	}
	return floorDiv(num, den).Int64(), true
}

func maxBig(a, b *big.Int) *big.Int {
	if a.Cmp(b) >= 0 {
		return a
	}
	return b
}

func minBig(a, b *big.Int) *big.Int {
	if a.Cmp(b) <= 0 {
		return a
	}
	return b
}
