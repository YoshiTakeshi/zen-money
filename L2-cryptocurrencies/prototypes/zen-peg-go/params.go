// Package zenpeg implements the Zen peg: how a chain reads, from its own
// payments, how many base units buy what one metal coin buys (the coin
// weight S), and how three chains check each other.
//
// It follows "Zen: A Peer-to-Peer Electronic Peg System", sections 5 to 9:
//
//	coin-priced payments   exact multiples of S/6 of a named recent block   (coinprice.go)
//	coin-days              only rested money counts, at most C/30 a day      (coindays.go)
//	shop ratios            each shop compared with itself                    (reading.go)
//	shop history           a shop weighs at most its own 90-day median       (history.go)
//	middle 20%             only the centre of the weight is averaged         (reading.go)
//	moving slowly          window, clip, anchor, band, metallic speeds       (smooth.go)
//	three chains           readings through partners, weighted vote          (vote.go)
//
// Every consensus value is an integer: logarithms are log2 in Q32.32 fixed
// point, weights are big integers. No floating point is used, so every node
// computes the same S on every CPU.
//
// Every limit is a ratio. The only absolute numbers are block counts, which
// follow from each chain's block time.
package zenpeg

// Q32 is 1.0 in Q32.32 fixed point.
const Q32 = int64(1) << 32

// Metal selects a chain.
type Metal int

const (
	Bronze Metal = iota // Jen, copper, 2.5-minute blocks
	Silver              // Ken, silver, 5-minute blocks
	Golden              // Yen, gold, 15-minute blocks
)

func (m Metal) String() string { return [...]string{"Jen", "Ken", "Yen"}[m] }

// Fixed-point constants. Each comment gives the formula that produced it.
const (
	// log2(1.10) x 2^32: the clip (a day's reading vs the window) and the band (S vs the anchor), 10%.
	Log2TenPercent = int64(590573138)
	// log2(1.029) x 2^32: how far the anchor may move in one day, 2.9%, before the speed factor.
	Log2AnchorPerDay = int64(177137260)
)

// SpeedQ32 is each chain's anchor speed relative to silver, from the metallic
// means m(n) = (n + sqrt(n^2+4)) / 2: bronze m(3) = 3.3028, silver m(2) = 2.4142,
// golden m(1) = 1.6180. Factor = m(n) / m(2), in Q32.32.
var SpeedQ32 = [3]int64{
	Bronze: 5875749176, // 1.36805
	Silver: 4294967296, // 1
	Golden: 2878537000, // 0.67021
}

// Params are the rules of one chain. Defaults() gives the values of the paper.
type Params struct {
	Metal     Metal
	DayBlocks uint64 // blocks in one day: 576 for Jen, 288 for Ken, 96 for Yen

	RestDays    uint64 // money younger than this does not count (3)
	FullDays    uint64 // money this old counts in full (30)
	HistoryDays int    // a shop's weight is capped at its median over this many days (90)

	TrimLowPermille, TrimHighPermille int64 // the middle of the weight that is averaged (400, 600)

	WindowGroups int   // Fibonacci groups of days in the window: 1,2,3,5,8,13 days -> 32 days (6)
	ClipLog2     int64 // largest gap between a day's reading and the window, log2 Q32.32 (10%)
	BandLog2     int64 // largest gap between S and the anchor, log2 Q32.32 (10%)
	AnchorLog2   int64 // largest anchor move per day before the speed factor, log2 Q32.32 (2.9%)
	Metallic     bool  // scale the anchor speed by the metallic factor
}

// Defaults returns the rules of the paper for one metal.
func Defaults(m Metal) Params {
	day := map[Metal]uint64{Bronze: 576, Silver: 288, Golden: 96}[m]
	return Params{
		Metal: m, DayBlocks: day,
		RestDays: 3, FullDays: 30, HistoryDays: 90,
		TrimLowPermille: 400, TrimHighPermille: 600,
		WindowGroups: 6, ClipLog2: Log2TenPercent, BandLog2: Log2TenPercent,
		AnchorLog2: Log2AnchorPerDay, Metallic: true,
	}
}

// anchorStepPerBlock is the largest anchor move in one block, log2 Q32.32.
func (p Params) anchorStepPerBlock() int64 {
	step := p.AnchorLog2
	if p.Metallic {
		step = mulQ32(step, SpeedQ32[p.Metal])
	}
	s := step / int64(p.DayBlocks)
	if s < 1 {
		s = 1
	}
	return s
}
