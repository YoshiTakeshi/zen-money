package zenpeg

import (
	"errors"
	"math/big"
)

// Coin-days (paper, section 7.1). Each payment counts by its value and by how
// long its money rested:
//
//	w = amount x min(age, FullDays) / FullDays,   w = 0 if age < RestDays
//
// The age of an account's money is the value-weighted average height at
// which it was received (its anchor). Receiving money moves the anchor toward
// now; spending leaves the anchor of what remains unchanged, and the spent
// money starts again at age zero in the receiver's account.
//
// A sum C spent every d days (RestDays <= d <= FullDays) earns C x d/FullDays
// each time, so C/FullDays per day whatever d is: capital cannot be multiplied
// by reusing it, only by holding more.

var ErrInsufficient = errors.New("zenpeg: insufficient balance")

// Account is a balance and the anchor height of its money.
type Account struct {
	Balance uint64
	Anchor  uint64
}

// Ledger tracks balances and the age of their money.
type Ledger struct {
	P    Params
	Accs map[string]*Account
}

func NewLedger(p Params) *Ledger { return &Ledger{P: p, Accs: map[string]*Account{}} }

func (l *Ledger) acc(a string) *Account {
	x := l.Accs[a]
	if x == nil {
		x = &Account{}
		l.Accs[a] = x
	}
	return x
}

// Credit adds money received at height h.
func (l *Ledger) Credit(a string, amount, h uint64) {
	x := l.acc(a)
	if amount == 0 {
		return
	}
	if x.Balance == 0 {
		x.Anchor = h
	} else {
		// anchor = (balance x anchor + amount x h) / (balance + amount), floored
		n := new(big.Int).Mul(new(big.Int).SetUint64(x.Balance), new(big.Int).SetUint64(x.Anchor))
		n.Add(n, new(big.Int).Mul(new(big.Int).SetUint64(amount), new(big.Int).SetUint64(h)))
		n.Quo(n, new(big.Int).SetUint64(x.Balance+amount))
		x.Anchor = n.Uint64()
	}
	x.Balance += amount
}

// Pay moves amount from one account to another at height h and returns the
// coin-days weight of the payment.
func (l *Ledger) Pay(from, to string, amount, h uint64) (*big.Int, error) {
	f := l.acc(from)
	if f.Balance < amount {
		return nil, ErrInsufficient
	}
	age := uint64(0)
	if h > f.Anchor {
		age = h - f.Anchor
	}
	w := l.P.Weight(amount, age)
	f.Balance -= amount
	l.Credit(to, amount, h)
	return w, nil
}

// Weight is the coin-days weight of amount whose money rested ageBlocks.
func (p Params) Weight(amount, ageBlocks uint64) *big.Int {
	rest, full := p.RestDays*p.DayBlocks, p.FullDays*p.DayBlocks
	if ageBlocks < rest {
		return new(big.Int)
	}
	if ageBlocks > full {
		ageBlocks = full
	}
	w := new(big.Int).Mul(new(big.Int).SetUint64(amount), new(big.Int).SetUint64(ageBlocks))
	return w.Quo(w, new(big.Int).SetUint64(full))
}
