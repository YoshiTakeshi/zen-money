package zenpeg

import (
	"math/big"
	"sort"
)

// Three chains (paper, section 8).
//
// Each chain c has its own reading Own[c] (log2 of base units per coin, from
// its own shops) and the honest volume behind it. For a partner d, sources
// estimate L(c,d) = log2( S_c / S_d ): how many of c's base units per c-coin,
// relative to d's base units per d-coin. A source can be:
//
//   - the built-in order book: L = log2(X) - log2(rho), where X is the
//     base-unit rate of ordinary trades (c base units per d base unit) and rho
//     the coin ratio of coin-quoted trades (c coins per d coin);
//   - shops that price in both metals, from their two price lists;
//   - the ratio implied through the third metal.
//
// Each source carries the aged volume behind it. The coin ratio between c and
// d is the weighted median of its sources, and Jen's reading through Ken is
//
//	Via(c,d) = Own[d] + L(c,d)
//
// The day value of c is the median of its three readings: its own and the
// two through partners. Each chain is one vote, so an attacker who inflates
// one chain's own volume gains nothing there. Volume decides between the
// sources of each coin ratio, where it matters: a cheap source (a few
// two-coin shops) cannot outvote a deep order book where every false price is
// filled at a loss. A reading through a partner whose ratio has no volume is
// left out. With only two readings the day value is their average.
//
// Readings through partners use each partner's reading from its OWN payments,
// never its published S, so an error cannot travel from chain to chain and back.

// Source is one estimate of L(c,d) with the volume behind it.
type Source struct {
	Log2   int64
	Volume *big.Int
}

// Own is one chain's reading from its own shops.
type Own struct {
	Log2   int64
	Volume *big.Int
	OK     bool
}

// WeightedMedian returns the lower weighted median: the first value, in
// increasing order, at which the cumulative weight reaches half the total.
func WeightedMedian(src []Source) (int64, bool) {
	s := make([]Source, 0, len(src))
	total := new(big.Int)
	for _, x := range src {
		if x.Volume != nil && x.Volume.Sign() > 0 {
			s = append(s, x)
			total.Add(total, x.Volume)
		}
	}
	if len(s) == 0 {
		return 0, false
	}
	sort.SliceStable(s, func(i, j int) bool { return s[i].Log2 < s[j].Log2 })
	acc := new(big.Int)
	for _, x := range s {
		acc.Add(acc, x.Volume)
		if new(big.Int).Mul(acc, big.NewInt(2)).Cmp(total) >= 0 {
			return x.Log2, true
		}
	}
	return s[len(s)-1].Log2, true
}

// Pair indexes the three links: 0 = Jen-Ken, 1 = Ken-Yen, 2 = Yen-Jen.
// Sources on link (a,b) estimate L(a,b); for the reverse direction the sign flips.
var pairOf = map[[2]Metal]int{{Bronze, Silver}: 0, {Silver, Golden}: 1, {Golden, Bronze}: 2}

func ratio(links [3][]Source, c, d Metal) (int64, *big.Int, bool) {
	if k, ok := pairOf[[2]Metal{c, d}]; ok {
		v, okm := WeightedMedian(links[k])
		return v, sumVol(links[k]), okm
	}
	k := pairOf[[2]Metal{d, c}]
	v, okm := WeightedMedian(links[k])
	return -v, sumVol(links[k]), okm
}

func sumVol(s []Source) *big.Int {
	t := new(big.Int)
	for _, x := range s {
		if x.Volume != nil {
			t.Add(t, x.Volume)
		}
	}
	return t
}

// Result is the day value of one chain and what the vote saw.
type Result struct {
	Value   int64
	OK      bool
	Via     [3]int64 // reading through each partner (own slot = own reading)
	ViaOK   [3]bool
	Suspect bool // both readings through partners disagree with the own reading
}

// DayValues combines the three chains. threshold (log2 Q32.32) is how far a
// reading through a partner must be from the own reading to count as a
// disagreement, for the Suspect flag only; it does not change the values.
func DayValues(own [3]Own, links [3][]Source, threshold int64) [3]Result {
	var out [3]Result
	for c := Bronze; c <= Golden; c++ {
		var votes []int64
		r := &out[c]
		if own[c].OK {
			votes = append(votes, own[c].Log2)
			r.Via[c], r.ViaOK[c] = own[c].Log2, true
		}
		dis := 0
		for d := Bronze; d <= Golden; d++ {
			if d == c || !own[d].OK {
				continue
			}
			l, _, ok := ratio(links, c, d)
			if !ok {
				continue
			}
			v := own[d].Log2 + l
			r.Via[d], r.ViaOK[d] = v, true
			votes = append(votes, v)
			if own[c].OK && abs64(v-own[c].Log2) > threshold {
				dis++
			}
		}
		r.Suspect = dis == 2
		switch len(votes) {
		case 0:
		case 1:
			r.Value, r.OK = votes[0], true
		case 2:
			r.Value, r.OK = floorDiv(big.NewInt(0).Add(big.NewInt(votes[0]), big.NewInt(votes[1])), big.NewInt(2)).Int64(), true
		default:
			sort.Slice(votes, func(i, j int) bool { return votes[i] < votes[j] })
			r.Value, r.OK = votes[1], true
		}
	}
	return out
}

func abs64(x int64) int64 {
	if x < 0 {
		return -x
	}
	return x
}
