package zenpeg

// Moving slowly (paper, section 7.5), once per block, in log2 Q32.32:
//
//	clip    a day's reading may differ from the previous window by at most 10%
//	window  past day readings, Fibonacci groups of days weighted 1, 1/2, 1/4 ...
//	          (the last day, the 2 days before it, the 3 before those, then 5, 8, 13)
//	anchor  follows the window by at most 2.9% a day x the metallic speed factor,
//	          spread evenly over the day's blocks
//	band    S stays within 10% of the anchor
//
// The day's reading is recomputed at every block over the last DayBlocks
// blocks (a sliding day), so the window samples readings one day apart.

// Smoother holds one chain's smoothing state.
type Smoother struct {
	P      Params
	hist   []int64 // clipped readings, one per block, oldest first
	have   []bool
	Window int64
	Anchor int64
	LogS   int64
}

// NewSmoother starts from a genesis coin weight.
func NewSmoother(p Params, genesisS uint64) *Smoother {
	l := Log2Q32(genesisS)
	return &Smoother{P: p, Window: l, Anchor: l, LogS: l}
}

func (sm *Smoother) span() int {
	days, a, b := 0, 1, 2
	for g := 0; g < sm.P.WindowGroups; g++ {
		days += a
		a, b = b, a+b
	}
	return days * int(sm.P.DayBlocks)
}

// window averages the clipped readings at 0, 1, 2 ... days back.
func (sm *Smoother) window() (int64, bool) {
	var num, den int64
	n := len(sm.hist)
	day, a, b := 0, 1, 2
	for g := 0; g < sm.P.WindowGroups; g++ {
		w := int64(1) << (sm.P.WindowGroups - 1 - g)
		for i := 0; i < a; i++ {
			k := n - 1 - (day+i)*int(sm.P.DayBlocks)
			if k >= 0 && sm.have[k] {
				num += w * sm.hist[k]
				den += w
			}
		}
		day += a
		a, b = b, a+b
	}
	if den == 0 {
		return 0, false
	}
	q := num / den
	if num%den != 0 && (num < 0) != (den < 0) {
		q--
	}
	return q, true
}

// Step takes this block's day value (ok = false if there was none) and
// returns the new coin weight S.
func (sm *Smoother) Step(reading int64, ok bool) uint64 {
	c := int64(0)
	if ok {
		c = clamp(reading, sm.Window-sm.P.ClipLog2, sm.Window+sm.P.ClipLog2)
	}
	sm.hist = append(sm.hist, c)
	sm.have = append(sm.have, ok)
	if extra := len(sm.hist) - sm.span(); extra > 0 {
		sm.hist, sm.have = sm.hist[extra:], sm.have[extra:]
	}
	if w, any := sm.window(); any {
		sm.Window = w
	}
	step := sm.P.anchorStepPerBlock()
	sm.Anchor += clamp(sm.Window-sm.Anchor, -step, step)
	sm.LogS = clamp(sm.Window, sm.Anchor-sm.P.BandLog2, sm.Anchor+sm.P.BandLog2)
	return sm.S()
}

// S returns the current coin weight, rounded down to a multiple of 6 so that
// every whole number of sixths of a coin is an exact amount of base units.
func (sm *Smoother) S() uint64 {
	s := Pow2Q32(sm.LogS)
	return s - s%6
}
