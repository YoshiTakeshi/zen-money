package zenpeg

import (
	"fmt"
	"math"
	"math/big"
)

// Economy is a small synthetic economy used by the tests and by cmd/pegsim.
// It is not consensus code and may use floating point.
//
// Customers hold aged money and buy from shops. A share Alpha of shops set
// their coin prices from the metal coin (truth T); the others convert their
// prices at the chain's current S. Each shop keeps a fixed pricing bias of
// spread Sigma. An optional attacker runs prepared shops and pays himself.
type Economy struct {
	P        Params
	T        float64 // true base units per coin
	Alpha    float64
	Sigma    float64
	Shops    int
	PerBlock int // honest payments per block

	// attacker
	AtkCapitalDays float64 // capital, in days of honest counted weight
	AtkFrom, AtkTo uint64  // attack days [from, to)
	AtkPush        float64 // reported ratio = T x (1 + push) during the attack
	AtkShops       int

	rng      uint64
	bias     []float64
	items    [][]float64
	vDay     float64 // measured honest counted weight per day
	atkCap   uint64
	atkSlots int
}

// NewEconomy returns an economy with sensible defaults for tests.
func NewEconomy(p Params, T float64) *Economy {
	return &Economy{P: p, T: T, Alpha: 0.8, Sigma: 0.04, Shops: 80, PerBlock: 150, AtkPush: 0.3, AtkShops: 8, rng: 88172645463325252}
}

func (e *Economy) rand() float64 {
	e.rng ^= e.rng << 13
	e.rng ^= e.rng >> 7
	e.rng ^= e.rng << 17
	return float64(e.rng>>11) / (1 << 53)
}

func (e *Economy) gauss() float64 {
	u := e.rand()
	for u == 0 {
		u = e.rand()
	}
	return math.Sqrt(-2*math.Log(u)) * math.Cos(2*math.Pi*e.rand())
}

func shop(i int) string     { return fmt.Sprintf("shop%03d", i) }
func customer(i int) string { return fmt.Sprintf("cust%03d", i) }
func atkShop(i int) string  { return fmt.Sprintf("evil-shop%d", i) }
func atkPayer(i int) string { return fmt.Sprintf("evil-payer%02d", i) }

// Setup funds customers (and the attacker) at genesis and draws price lists.
func (e *Economy) Setup(c *Chain) {
	e.bias = make([]float64, e.Shops)
	e.items = make([][]float64, e.Shops)
	for i := 0; i < e.Shops; i++ {
		e.bias[i] = e.Sigma * e.gauss()
		// each shop sells goods from 1/6 coin to about 60 coins
		base := math.Exp(math.Log(0.2) + e.rand()*math.Log(300))
		for k := 0; k < 6; k++ {
			e.items[i] = append(e.items[i], base*math.Exp(0.2*e.gauss())) // one shop's goods are of similar price
		}
	}
	for i := 0; i < 200; i++ {
		c.Ledger.Credit(customer(i), uint64(1e15), 0)
	}
}

// honest returns this block's honest payments.
func (e *Economy) honest(c *Chain) []Payment {
	var out []Payment
	s := c.S()
	for n := 0; n < e.PerBlock; n++ {
		i := int(e.rand() * float64(e.Shops))
		price := e.items[i][int(e.rand()*6)] // in coins, true value
		ordinary := price * e.T * (1 + 0.01*e.gauss())
		cu := customer(int(e.rand() * 200))
		if e.rand() < 0.5 {
			// coin-priced: metal shops price from the metal coin, others convert at S
			var coins float64
			if float64(i)/float64(e.Shops) < e.Alpha {
				coins = price * math.Exp(e.bias[i])
			} else {
				coins = ordinary / float64(s) * math.Exp(e.bias[i])
			}
			k := uint64(math.Max(1, math.Round(coins*6)))
			amt, ok := CoinAmount(k, s)
			if ok {
				out = append(out, Payment{From: cu, To: shop(i), Amount: amt, Ref: c.Height})
			}
		} else {
			out = append(out, Payment{From: cu, To: shop(i), Amount: uint64(ordinary), Ref: c.Height})
		}
	}
	return out
}

// attacker returns this block's attacker payments: his capital is split into
// 30 payer accounts; each day one account (aged 30 days) pays its whole
// balance to his shops and is refilled by them, so his counted weight is C/30 a day.
// Before the attack his shops report the honest ratio, building their history.
func (e *Economy) attacker(c *Chain) []Payment {
	if e.AtkCapitalDays <= 0 {
		return nil
	}
	h := c.Height + 1
	D := c.P.DayBlocks
	if e.vDay == 0 {
		// measure the honest counted weight per day once money is aged and shops have history
		if c.Height < 40*D || !c.LastOwn.OK {
			return nil
		}
		e.vDay, _ = new(big.Float).SetInt(c.LastOwn.Volume).Float64()
	}
	day := h / D
	if e.atkCap == 0 {
		e.atkCap = uint64(e.AtkCapitalDays * e.vDay)
		for k := 0; k < 30; k++ {
			c.Ledger.Credit(atkPayer(k), e.atkCap/30, 0)
		}
	}
	if day >= e.AtkTo {
		return nil
	}
	payer := atkPayer(int(day % 30))
	bal := c.Ledger.Accs[payer].Balance
	if bal == 0 {
		return nil
	}
	per := bal / D / 2 / uint64(e.AtkShops) // spread over the day's blocks, half ordinary, half coin-priced
	if h%D == D-1 {
		per = 0 // the last block of the day refills the payer
	}
	s := c.S()
	ratio := e.T
	if day >= e.AtkFrom {
		ratio = e.T * (1 + e.AtkPush)
	}
	var out []Payment
	for j := 0; j < e.AtkShops && per > 0; j++ {
		out = append(out, Payment{From: payer, To: atkShop(j), Amount: per, Ref: c.Height})
		// a coin price whose ratio ordinary/coins = ratio
		k := uint64(math.Max(1, math.Round(float64(per)/ratio*6)))
		if amt, ok := CoinAmount(k, s); ok && amt <= c.Ledger.Accs[payer].Balance {
			out = append(out, Payment{From: payer, To: atkShop(j), Amount: amt, Ref: c.Height})
		}
	}
	if h%D == D-1 {
		for j := 0; j < e.AtkShops; j++ {
			if a := c.Ledger.Accs[atkShop(j)]; a != nil && a.Balance > 0 {
				out = append(out, Payment{From: atkShop(j), To: payer, Amount: a.Balance, Ref: c.Height})
			}
		}
	}
	return out
}

// Block produces and runs one block on a single chain.
func (e *Economy) Block(c *Chain) uint64 {
	pays := append(e.honest(c), e.attacker(c)...)
	own := c.OwnReading(c.Observe(pays))
	return c.Commit(own.Log2, own.OK)
}

// Payments returns the payments of one block without running it (for Tri).
func (e *Economy) Payments(c *Chain) []Payment { return append(e.honest(c), e.attacker(c)...) }

// Err is log(S/T) as a fraction (0.05 = 5%).
func (e *Economy) Err(c *Chain) float64 { return float64(c.S())/e.T - 1 }
