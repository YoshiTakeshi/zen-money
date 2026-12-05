package zenpeg

import (
	"math/big"
	"sort"
)

// Payment is one transfer as the peg sees it. Ref is the height of the block
// whose S the payer used; a payment is coin-priced only if Ref lies within
// the last day and Amount is an exact number of sixths of that block's S.
type Payment struct {
	From, To string
	Amount   uint64
	Ref      uint64
}

// Chain runs the peg of one chain, block by block.
type Chain struct {
	P       Params
	Ledger  *Ledger
	History *History
	Smooth  *Smoother

	Height uint64
	sAt    map[uint64]uint64 // S of each block in the last day
	day    [][]Obs           // observations of the last DayBlocks blocks
	dayW   map[string]*big.Int

	LastOwn Own // the chain's own reading at the last block
}

// NewChain starts a chain with a genesis coin weight.
func NewChain(p Params, genesisS uint64) *Chain {
	c := &Chain{P: p, Ledger: NewLedger(p), History: NewHistory(p.HistoryDays), Smooth: NewSmoother(p, genesisS),
		sAt: map[uint64]uint64{0: genesisS}, dayW: map[string]*big.Int{}}
	return c
}

// S returns the published coin weight at the current height.
func (c *Chain) S() uint64 { return c.Smooth.S() }

// SAt returns the S of a recent block (0 if outside the last day).
func (c *Chain) SAt(h uint64) uint64 { return c.sAt[h] }

// Observe applies a block's payments to the ledger and returns its
// observations. Invalid payments (insufficient balance) are skipped, as a
// node would reject them.
func (c *Chain) Observe(pays []Payment) []Obs {
	h := c.Height + 1
	var obs []Obs
	for _, p := range pays {
		w, err := c.Ledger.Pay(p.From, p.To, p.Amount, h)
		if err != nil {
			continue
		}
		o := Obs{Shop: p.To, Weight: w}
		inDay := p.Ref <= c.Height && p.Ref+c.P.DayBlocks > c.Height
		if k, ok := CoinSixths(p.Amount, c.sAt[p.Ref]); ok && inDay {
			o.Coin, o.Log2 = true, coinLog2(k)
		} else {
			o.Log2 = Log2Q32(p.Amount)
		}
		obs = append(obs, o)
		if c.dayW[p.To] == nil {
			c.dayW[p.To] = new(big.Int)
		}
		c.dayW[p.To].Add(c.dayW[p.To], w)
	}
	return obs
}

// OwnReading adds a block's observations to the sliding day and returns the
// chain's own reading over the last day.
func (c *Chain) OwnReading(obs []Obs) Own {
	c.day = append(c.day, obs)
	if len(c.day) > int(c.P.DayBlocks) {
		c.day = c.day[len(c.day)-int(c.P.DayBlocks):]
	}
	var all []Obs
	for _, b := range c.day {
		all = append(all, b...)
	}
	est := ShopRatios(all)
	c.History.Apply(est)
	v, ok := TrimmedMiddle(est, c.P.TrimLowPermille, c.P.TrimHighPermille)
	vol := new(big.Int)
	for _, e := range est {
		vol.Add(vol, e.Weight)
	}
	c.LastOwn = Own{Log2: v, Volume: vol, OK: ok}
	return c.LastOwn
}

// Commit smooths the block's day value into S and closes the day when due.
func (c *Chain) Commit(value int64, ok bool) uint64 {
	c.Smooth.Step(value, ok)
	s := c.S()
	c.Height++
	c.sAt[c.Height] = s
	if old := c.Height - c.P.DayBlocks; c.Height >= c.P.DayBlocks {
		delete(c.sAt, old)
	}
	if c.Height%c.P.DayBlocks == 0 {
		c.History.EndDay(c.dayW)
		c.dayW = map[string]*big.Int{}
	}
	return s
}

// Block runs one block on a chain alone: its own reading is its day value.
func (c *Chain) Block(pays []Payment) uint64 {
	own := c.OwnReading(c.Observe(pays))
	return c.Commit(own.Log2, own.OK)
}

// Tri runs three chains that read each other.
type Tri struct {
	C         [3]*Chain
	Threshold int64 // disagreement flag, log2 Q32.32
	Last      [3]Result
}

// NewTri starts three chains with their genesis coin weights.
func NewTri(p [3]Params, genesisS [3]uint64) *Tri {
	t := &Tri{Threshold: Log2Q32(103) - Log2Q32(100)} // 3%
	for m := 0; m < 3; m++ {
		t.C[m] = NewChain(p[m], genesisS[m])
	}
	return t
}

// Block runs one step of all three chains. links holds the day's sources for
// each link (see vote.go). For simplicity all three chains step together; on
// a real network each chain steps at its own block time and uses the
// partners' latest own readings.
func (t *Tri) Block(pays [3][]Payment, links [3][]Source) [3]uint64 {
	var own [3]Own
	for m := 0; m < 3; m++ {
		own[m] = t.C[m].OwnReading(t.C[m].Observe(pays[m]))
	}
	t.Last = DayValues(own, links, t.Threshold)
	var s [3]uint64
	for m := 0; m < 3; m++ {
		s[m] = t.C[m].Commit(t.Last[m].Value, t.Last[m].OK)
	}
	return s
}

// SortedShops lists the shops of the current day with their capped weights,
// for reports and tests.
func (c *Chain) SortedShops() []ShopEst {
	var all []Obs
	for _, b := range c.day {
		all = append(all, b...)
	}
	est := ShopRatios(all)
	c.History.Apply(est)
	sort.Slice(est, func(i, j int) bool { return est[i].Log2 < est[j].Log2 })
	return est
}
