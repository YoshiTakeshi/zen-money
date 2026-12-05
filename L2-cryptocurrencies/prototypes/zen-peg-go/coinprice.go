package zenpeg

import "math/bits"

// CoinSixths reports whether amount is a coin-priced payment for the coin
// weight s: an exact whole number of sixths of s (paper, section 5).
// It returns the number of sixths.
//
// The payment names the block whose S it used (the caller looks up s), and
// that block must lie within the last day. Naming the block fixes the mark
// when the payer signs, so a block producer cannot relabel a payment.
func CoinSixths(amount, s uint64) (uint64, bool) {
	if s == 0 || amount == 0 {
		return 0, false
	}
	hi, lo := bits.Mul64(amount, 6)
	if hi >= s {
		return 0, false
	}
	q, r := bits.Div64(hi, lo, s)
	if r != 0 || q == 0 {
		return 0, false
	}
	return q, true
}

// CoinAmount is what a wallet pays for a price of k sixths of a coin at coin weight s.
// It is exact when 6 divides k*s; wallets choose s values that make it so, or
// the payment is ordinary. The protocol never rounds a coin-priced amount.
func CoinAmount(sixths, s uint64) (uint64, bool) {
	hi, lo := bits.Mul64(sixths, s)
	if hi >= 6 {
		return 0, false
	}
	q, r := bits.Div64(hi, lo, 6)
	return q, r == 0
}

var log2Six = Log2Q32(6)

// coinLog2 is log2 of a price in coins, from its count in sixths.
func coinLog2(sixths uint64) int64 { return Log2Q32(sixths) - log2Six }
