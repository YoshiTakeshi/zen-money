package zenpeg

import (
	"math/big"
	"math/bits"
)

// Log2Q32 returns log2(n) in Q32.32 for n >= 1, bit by bit by repeated
// squaring of the mantissa (the same routine as the Jen-0 reward).
func Log2Q32(n uint64) int64 {
	if n == 0 {
		panic("zenpeg: log2 of zero")
	}
	k := bits.Len64(n) - 1
	var m uint64
	if k <= 62 {
		m = n << (62 - k)
	} else {
		m = n >> (k - 62)
	}
	frac := int64(0)
	for i := 1; i <= 32; i++ {
		hi, lo := bits.Mul64(m, m)
		m = hi<<2 | lo>>62
		if m >= 1<<63 {
			frac |= 1 << (32 - i)
			m >>= 1
		}
	}
	return int64(k)<<32 | frac
}

// exp2Q62 holds 2^(2^-i) in Q2.62 for i = 1..32, computed once at start-up
// with big integers (integer square roots), so it is identical everywhere.
var exp2Q62 = func() [32]uint64 {
	var t [32]uint64
	x := new(big.Int).Lsh(big.NewInt(2), 124) // 2 in Q4.124
	for i := 0; i < 32; i++ {
		x.Sqrt(x)                                     // sqrt in Q2.62
		t[i] = x.Uint64()                             // 2^(2^-(i+1)) in Q2.62
		x = new(big.Int).Lsh(new(big.Int).Set(x), 62) // back to Q4.124 for the next root
	}
	return t
}()

// Pow2Q32 returns 2^e rounded to the nearest integer for e in log2 Q32.32 (e >= 0), saturating at the uint64 maximum.
func Pow2Q32(e int64) uint64 {
	intPart := e >> 32
	f := uint64(e) & (1<<32 - 1)
	acc := uint64(1) << 62
	for i := 1; i <= 32; i++ {
		if f&(1<<(32-i)) != 0 {
			hi, lo := bits.Mul64(acc, exp2Q62[i-1])
			acc = hi<<2 | lo>>62
		}
	}
	r := new(big.Int).SetUint64(acc)
	if s := intPart - 62; s >= 0 {
		r.Lsh(r, uint(s))
	} else {
		r.Add(r, new(big.Int).Lsh(big.NewInt(1), uint(-s-1))) // round to nearest
		r.Rsh(r, uint(-s))
	}
	if !r.IsUint64() {
		return ^uint64(0)
	}
	return r.Uint64()
}

// mulQ32 multiplies two Q32.32 values.
func mulQ32(a, b int64) int64 {
	r := new(big.Int).Mul(big.NewInt(a), big.NewInt(b))
	return floorDiv(r, big.NewInt(Q32)).Int64()
}

// floorDiv divides rounding toward minus infinity.
func floorDiv(a, b *big.Int) *big.Int {
	if b.Sign() <= 0 {
		panic("zenpeg: divisor must be positive")
	}
	q, _ := new(big.Int).DivMod(a, b, new(big.Int)) // Euclidean, equal to floor for b > 0
	return q
}

func clamp(x, lo, hi int64) int64 {
	if x < lo {
		return lo
	}
	if x > hi {
		return hi
	}
	return x
}
