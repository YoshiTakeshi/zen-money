// pegsim runs the Zen peg on a synthetic economy and prints how far the coin
// weight S strays from the metal coin under an attack.
//
//	go run ./cmd/pegsim                 # one chain, attacker capital 0, 4, 13, 20, 40 days
//	go run ./cmd/pegsim -tri            # three chains: the attack on Jen is outvoted
//	go run ./cmd/pegsim -capital 13 -alpha 0.5 -sigma 0.06
package main

import (
	"flag"
	"fmt"
	"math"
	"math/big"

	"zenpeg"
)

func main() {
	capital := flag.Float64("capital", -1, "attacker capital in days of honest coin-priced trade (-1 = sweep)")
	alpha := flag.Float64("alpha", 0.8, "share of shops pricing from the metal coin")
	sigma := flag.Float64("sigma", 0.04, "spread between shops' prices")
	day := flag.Uint64("day", 12, "blocks per day in the simulation (the rules are per day)")
	tri := flag.Bool("tri", false, "run three chains reading each other")
	flag.Parse()

	caps := []float64{0, 4, 13, 20, 40}
	if *capital >= 0 {
		caps = []float64{*capital}
	}
	fmt.Println("attack held from day 140 to day 200; error = S / metal - 1")
	fmt.Println("capital (days)   largest error during attack   error at day 205")
	for _, c := range caps {
		var worst, last float64
		if *tri {
			worst, last = runTri(c, *alpha, *sigma, *day)
		} else {
			worst, last = runOne(c, *alpha, *sigma, *day)
		}
		fmt.Printf("%14.0f   %27.2f%%   %15.2f%%\n", c, worst*100, last*100)
	}
}

func runOne(capDays, alpha, sigma float64, day uint64) (worst, last float64) {
	p := zenpeg.Defaults(zenpeg.Bronze)
	p.DayBlocks = day
	e := zenpeg.NewEconomy(p, 6e6)
	e.Alpha, e.Sigma = alpha, sigma
	e.AtkCapitalDays, e.AtkFrom, e.AtkTo = capDays, 140, 200
	c := zenpeg.NewChain(p, 6_000_000)
	e.Setup(c)
	for h := uint64(0); h < 205*day; h++ {
		e.Block(c)
		if d := c.Height / day; d >= 140 && d < 200 {
			worst = math.Max(worst, math.Abs(e.Err(c)))
		}
	}
	return worst, e.Err(c)
}

func runTri(capDays, alpha, sigma float64, day uint64) (worst, last float64) {
	T := [3]float64{6e6, 4.2e6, 9.6e6}
	var ps [3]zenpeg.Params
	var es [3]*zenpeg.Economy
	var gs [3]uint64
	for m := 0; m < 3; m++ {
		ps[m] = zenpeg.Defaults(zenpeg.Metal(m))
		ps[m].DayBlocks = day
		es[m] = zenpeg.NewEconomy(ps[m], T[m])
		es[m].Alpha, es[m].Sigma = alpha, sigma
		gs[m] = uint64(T[m])
	}
	es[0].AtkCapitalDays, es[0].AtkFrom, es[0].AtkTo = capDays, 140, 200
	t := zenpeg.NewTri(ps, gs)
	for m := 0; m < 3; m++ {
		es[m].Setup(t.C[m])
	}
	deep := new(big.Int).Lsh(big.NewInt(1), 80)
	lg := func(x float64) int64 { return int64(math.Round(math.Log2(x) * float64(zenpeg.Q32))) }
	links := [3][]zenpeg.Source{{{Log2: lg(T[0] / T[1]), Volume: deep}}, {{Log2: lg(T[1] / T[2]), Volume: deep}}, {{Log2: lg(T[2] / T[0]), Volume: deep}}}
	for h := uint64(0); h < 205*day; h++ {
		var pays [3][]zenpeg.Payment
		for m := 0; m < 3; m++ {
			pays[m] = es[m].Payments(t.C[m])
		}
		t.Block(pays, links)
		if d := t.C[0].Height / day; d >= 140 && d < 200 {
			worst = math.Max(worst, math.Abs(es[0].Err(t.C[0])))
		}
	}
	return worst, es[0].Err(t.C[0])
}
