package zenpeg

import (
	"math/big"
	"sort"
)

// Shop history (paper, section 7.2). At the end of each day every known shop
// records the weight it received that day (zero if none). A shop's weight in
// the reading is capped at the median of its own recorded days, up to the
// last HistoryDays. A new address has no recorded day and weighs nothing: an
// attacker cannot open a large shop on the day of the attack.
type History struct {
	Days int
	Rec  map[string][]*big.Int // oldest first, at most Days entries
}

func NewHistory(days int) *History { return &History{Days: days, Rec: map[string][]*big.Int{}} }

// Cap returns the median of a shop's recorded days (lower median), or zero.
func (h *History) Cap(shop string) *big.Int {
	r := h.Rec[shop]
	if len(r) == 0 {
		return new(big.Int)
	}
	c := make([]*big.Int, len(r))
	copy(c, r)
	sort.Slice(c, func(a, b int) bool { return c[a].Cmp(c[b]) < 0 })
	return new(big.Int).Set(c[(len(c)-1)/2])
}

// Apply caps each estimate's weight in place.
func (h *History) Apply(est []ShopEst) {
	for i := range est {
		if c := h.Cap(est[i].Shop); est[i].Raw.Cmp(c) > 0 {
			est[i].Weight = c
		} else {
			est[i].Weight = new(big.Int).Set(est[i].Raw)
		}
	}
}

// EndDay records one day: weights maps shop -> weight received that day.
// Shops seen before and silent today record zero; shops silent for the whole
// history are forgotten.
func (h *History) EndDay(weights map[string]*big.Int) {
	for shop := range weights {
		if _, ok := h.Rec[shop]; !ok {
			h.Rec[shop] = nil
		}
	}
	names := make([]string, 0, len(h.Rec))
	for s := range h.Rec {
		names = append(names, s)
	}
	sort.Strings(names)
	for _, s := range names {
		w := weights[s]
		if w == nil {
			w = new(big.Int)
		}
		r := append(h.Rec[s], new(big.Int).Set(w))
		if len(r) > h.Days {
			r = r[len(r)-h.Days:]
		}
		silent := true
		for _, x := range r {
			if x.Sign() != 0 {
				silent = false
				break
			}
		}
		if silent && len(r) == h.Days {
			delete(h.Rec, s)
			continue
		}
		h.Rec[s] = r
	}
}
