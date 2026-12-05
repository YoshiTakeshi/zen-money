/-
  ZenPeg.lean — machine-checked properties of Zen's peg rules.

  Author: Justus L. Ludovic (drafted with Claude).
  Lean 4 core only, no external library. Checked with Lean 4.15.0:  lean ZenPeg.lean

  All quantities are integers in fixed-point units, as a node computes them.
  A "log unit" is 1/10,000 of a natural log, so
      log 1.029 ≈ 0.0286  →  ANCHOR = 286 units   (anchor speed per day)
      log 1.10  ≈ 0.0953  →  BAND   = 953 units   (band around the anchor)
  Errors are log(S / T) in these units: 0 means the coin buys exactly one metal coin.

  What is proved (theorem names in brackets):
    1. Speed      : S moves at most n·ANCHOR + 2·BAND in n days, whatever happens. [speed_bound]
    2. Counting   : a coin counts at most once per rest, weighted by min(age,30)/30;
                    over D days, capital C counts at most C·(D+30)/30.            [coin_days_bound]
    3. Breakdown  : k fake payments change the count of payments at or below any price
                    by at most k, so a middle-band value stays between honest values
                    of nearby rank.                                               [rank_shift_*]
    4. Threshold  : to hold 40% of a day's weight with capital that counts C/30 a day,
                    C ≥ 20·H, where H is the honest weight.                       [capital_needed]
    5. Influence  : a receiver group that keeps disagreeing loses 1/5 of its influence
                    a day, so its total weight over any attack is ≤ 5× its start.  [influence_total]
    6. Median of three: with at most one reading corrupted, the median stays inside
                    the honest readings.                                         [med3_*]
    7. Common mode: pushing all three chains by the same amount gives exactly the same
                    nine readings as a real equal move of all three metals.        [common_mode_*]
    8. Cost       : on every day S is pushed outside the honest band, at least two of
                    three readings are corrupted; so the total cost over n days is at
                    least n × (cheapest pair of readings), and that bound grows in
                    proportion to the honest volume.                              [attack_cost_*]
    9. Convergence: with a share p/q of shops pricing from the metal coin, each reading
                    shrinks the error by (q-p)/q.                                 [contraction_*]
-/

namespace ZenPeg

/-! ## Constants -/

def ANCHOR : Int := 286
def BAND   : Int := 953

/-! ## 1. Speed: anchor and band -/

/-- One day of smoothing. Given the anchor `A` and the day's target `t`
    (window value after the clip), the new S is the target clamped to the band
    around the anchor, and the anchor moves toward the new S by at most ANCHOR. -/
def stepS (A t : Int) : Int := max (A - BAND) (min (A + BAND) t)

def stepA (A t : Int) : Int :=
  A + max (-ANCHOR) (min ANCHOR (stepS A t - A))

theorem stepS_in_band (A t : Int) :
    A - BAND ≤ stepS A t ∧ stepS A t ≤ A + BAND := by
  unfold stepS BAND; omega

theorem stepA_slow (A t : Int) :
    A - ANCHOR ≤ stepA A t ∧ stepA A t ≤ A + ANCHOR := by
  unfold stepA stepS ANCHOR BAND; omega

/-- After a step, the new S is still within the band of the NEW anchor. -/
theorem band_kept (A t : Int) :
    stepA A t - BAND ≤ stepS A t ∧ stepS A t ≤ stepA A t + BAND := by
  unfold stepA stepS ANCHOR BAND; omega

/-- Run the smoothing over a list of daily targets: returns the final anchor. -/
def runA : Int → List Int → Int
  | A, [] => A
  | A, t :: ts => runA (stepA A t) ts

/-- Final S after a nonempty list of targets. -/
def runS : Int → List Int → Int
  | A, [] => A
  | A, [t] => stepS A t
  | A, t :: ts => runS (stepA A t) ts

theorem runA_bound (A : Int) (ts : List Int) :
    A - ANCHOR * ts.length ≤ runA A ts ∧ runA A ts ≤ A + ANCHOR * ts.length := by
  induction ts generalizing A with
  | nil => simp [runA]
  | cons t ts ih =>
    have h1 := stepA_slow A t
    have h2 := ih (stepA A t)
    simp only [runA, List.length_cons]
    constructor <;> (unfold ANCHOR at *; omega)

/-- **Speed bound.** Starting from anchor `A` (and an S within the band of it), after
    any n days of targets — whatever an attacker does — the final S is within
    n·ANCHOR + BAND of the starting anchor, hence within n·ANCHOR + 2·BAND of the
    starting S. With ANCHOR ≈ 2.9 %/day and BAND ≈ 10 %, no amount of money makes S jump. -/
theorem speed_bound (A : Int) (ts : List Int) (h : ts ≠ []) :
    A - ANCHOR * ts.length - BAND ≤ runS A ts ∧
    runS A ts ≤ A + ANCHOR * ts.length + BAND := by
  induction ts generalizing A with
  | nil => exact absurd rfl h
  | cons t ts ih =>
    cases ts with
    | nil =>
      have := stepS_in_band A t
      simp only [runS, List.length_cons, List.length_nil]
      unfold ANCHOR BAND at *; omega
    | cons t2 ts2 =>
      have hA := stepA_slow A t
      have hi := ih (stepA A t) (by simp)
      simp only [runS, List.length_cons] at *
      unfold ANCHOR BAND at *; omega

/-! ## 2. Counting: coin-days -/

/-- Weight of one spend of one coin, in 1/30 units: min(age, 30), and 0 if the coin
    has rested less than the 3-day rest period. -/
def spendWeight (age : Nat) : Nat := if age < 3 then 0 else min age 30

theorem spendWeight_le (age : Nat) : spendWeight age ≤ age := by
  unfold spendWeight; split <;> omega

/-- Total weight of a list of spends of one coin, where `gaps` are the days between
    consecutive spends (the coin's age at each spend). -/
def coinWeight : List Nat → Nat
  | [] => 0
  | g :: gs => spendWeight g + coinWeight gs

theorem coinWeight_le_sum (gs : List Nat) : coinWeight gs ≤ gs.foldr (· + ·) 0 := by
  induction gs with
  | nil => simp [coinWeight]
  | cons g gs ih =>
    have := spendWeight_le g
    simp only [coinWeight, List.foldr_cons]; omega

/-- **Coin-days bound.** A coin's ages at its spends add up to the time between them:
    at most the D days observed plus at most 30 days of age it may carry in. So one
    coin counts at most (D + 30)/30 over D days, however it is cycled, and capital C
    (C coins) counts at most C·(D + 30)/30 — on average C/30 a day. -/
theorem coin_days_bound (gs : List Nat) (D : Nat)
    (h : gs.foldr (· + ·) 0 ≤ D + 30) : coinWeight gs ≤ D + 30 :=
  Nat.le_trans (coinWeight_le_sum gs) h

theorem capital_days_bound (C D w : Nat) (hw : w ≤ D + 30) : C * w ≤ C * (D + 30) :=
  Nat.mul_le_mul_left C hw

/-! ## 3. Breakdown: fake payments shift ranks by at most their number

  The reading uses the middle 20 % of payments sorted by price. Rather than define
  sorting, we use counts: `cnt L v` = number of payments in L priced at or below v.
  A value at rank r of the combined list is > v exactly when cnt ≤ r. -/

def cnt (L : List Int) (v : Int) : Nat := (L.filter (fun x => decide (x ≤ v))).length

theorem cnt_append (H F : List Int) (v : Int) : cnt (H ++ F) v = cnt H v + cnt F v := by
  simp [cnt, List.filter_append]

theorem cnt_le_length (F : List Int) (v : Int) : cnt F v ≤ F.length := by
  unfold cnt; exact List.length_filter_le _ _

/-- Adding k fake payments never lowers, and raises by at most k, the number of
    payments at or below any price. -/
theorem rank_shift_count (H F : List Int) (v : Int) :
    cnt H v ≤ cnt (H ++ F) v ∧ cnt (H ++ F) v ≤ cnt H v + F.length := by
  rw [cnt_append]; have := cnt_le_length F v; omega

/-- **Breakdown (upper side).** If at least r+1 honest payments are priced at or below v,
    then the payment of rank r in the combined list is also at or below v: fakes cannot
    push the rank-r value above an honest value of rank r. -/
theorem rank_shift_upper (H F : List Int) (v : Int) (r : Nat)
    (h : r + 1 ≤ cnt H v) : r + 1 ≤ cnt (H ++ F) v := by
  have := (rank_shift_count H F v).1; omega

/-- **Breakdown (lower side).** If fewer than r+1−k honest payments are at or below v
    (k = number of fakes), the payment of rank r in the combined list is above v:
    fakes can pull the rank-r value down by at most k honest ranks.
    With N payments, the middle 20 % are ranks 0.4N..0.6N; if k < 0.4N every rank in
    the middle band stays between honest values of rank ≥ 0 and < number of honest
    payments, i.e. inside the honest distribution. -/
theorem rank_shift_lower (H F : List Int) (v : Int) (r : Nat)
    (h : cnt H v + F.length < r + 1) : cnt (H ++ F) v < r + 1 := by
  have := (rank_shift_count H F v).2; omega

/-! ## 4. Threshold: capital needed to hold 40 % of a day -/

/-- **Capital needed.** To hold a share of at least 2/5 (40 %) of a day's counted weight,
    with honest weight H and attacker weight a, and with the attacker's capital C counting
    at most C/30 a day (30·a ≤ C), the attacker needs C ≥ 20·H. -/
theorem capital_needed (H a C : Nat)
    (share : 5 * a ≥ 2 * (H + a)) (count : 30 * a ≤ C) : C ≥ 20 * H := by
  omega

/-! ## 5. Influence: a disagreeing group fades -/

/-- Influence of a disagreeing group after k days, starting from w0 (fixed-point integer). -/
def infl (w0 : Nat) : Nat → Nat
  | 0 => w0
  | k + 1 => infl w0 k * 4 / 5

/-- Sum of the group's influence over the first n days. -/
def inflSum (w0 : Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => inflSum w0 n + infl w0 n

theorem influence_invariant (w0 n : Nat) : inflSum w0 n + 5 * infl w0 n ≤ 5 * w0 := by
  induction n with
  | zero => simp [inflSum, infl]
  | succ n ih =>
    simp only [inflSum, infl]
    have : 5 * (infl w0 n * 4 / 5) ≤ 4 * infl w0 n := by omega
    omega

/-- **Influence total.** However long an attack lasts, a receiver group that keeps
    disagreeing contributes in total at most 5 days' worth of its starting influence. -/
theorem influence_total (w0 n : Nat) : inflSum w0 n ≤ 5 * w0 := by
  have := influence_invariant w0 n; omega

/-! ## 6. Median of three -/

def med3 (a b c : Int) : Int := max (min a b) (min (max a b) c)

/-- The median lies between the two readings it is not compared away from:
    if two of the three are in [lo, hi], the median is in [lo, hi]. -/
theorem med3_two_in (a b c lo hi : Int)
    (hab : (lo ≤ a ∧ a ≤ hi ∧ lo ≤ b ∧ b ≤ hi) ∨
           (lo ≤ a ∧ a ≤ hi ∧ lo ≤ c ∧ c ≤ hi) ∨
           (lo ≤ b ∧ b ≤ hi ∧ lo ≤ c ∧ c ≤ hi)) :
    lo ≤ med3 a b c ∧ med3 a b c ≤ hi := by
  unfold med3; omega

/-- **One corrupted reading cannot move the median outside the honest band.** -/
theorem med3_one_corrupted (h1 h2 x truth δ : Int)
    (g1 : truth - δ ≤ h1 ∧ h1 ≤ truth + δ) (g2 : truth - δ ≤ h2 ∧ h2 ≤ truth + δ) :
    (truth - δ ≤ med3 x h1 h2 ∧ med3 x h1 h2 ≤ truth + δ) ∧
    (truth - δ ≤ med3 h1 x h2 ∧ med3 h1 x h2 ≤ truth + δ) ∧
    (truth - δ ≤ med3 h1 h2 x ∧ med3 h1 h2 x ≤ truth + δ) := by
  unfold med3; omega

/-- Contrapositive: if the median is outside the honest band, at least two of the three
    readings are outside it. -/
theorem med3_outside_needs_two (a b c lo hi : Int)
    (hout : med3 a b c < lo ∨ hi < med3 a b c) :
    ((a < lo ∨ hi < a) ∧ (b < lo ∨ hi < b)) ∨
    ((a < lo ∨ hi < a) ∧ (c < lo ∨ hi < c)) ∨
    ((b < lo ∨ hi < b) ∧ (c < lo ∨ hi < c)) := by
  unfold med3 at hout; omega

/-- The median moves exactly with a common shift. -/
theorem med3_shift (a b c d : Int) : med3 (a + d) (b + d) (c + d) = med3 a b c + d := by
  unfold med3; omega

/-! ## 7. Common mode: what no internal rule can see

  Readings of the three chains (0 = Jen, 1 = Ken, 2 = Yen), as log errors:
    own i        = u i + p i + e i       (real move u, attacker push p, honest noise e)
    through j    = own j + ratio i j     (j's own-payment reading times the market ratio)
    ratio i j    = u i - u j + m i j     (true metal ratio plus market noise / push m) -/

structure World where
  u : Fin 3 → Int        -- real change of each metal against the base units
  p : Fin 3 → Int        -- attacker's push on each chain's payments
  e : Fin 3 → Int        -- honest noise of each chain's own reading
  m : Fin 3 → Fin 3 → Int -- market noise or push on each pair

def own (w : World) (i : Fin 3) : Int := w.u i + w.p i + w.e i
def ratio (w : World) (i j : Fin 3) : Int := w.u i - w.u j + w.m i j
def through (w : World) (i j : Fin 3) : Int := own w j + ratio w i j

/-- An attacker who pushes all three chains' payments by the same d, with honest markets. -/
def pushAll (w : World) (d : Int) : World := { w with p := fun i => w.p i + d }
/-- The same world in which all three metals really moved by d against the base units. -/
def moveAll (w : World) (d : Int) : World := { w with u := fun i => w.u i + d }

/-- **Common-mode blindness (own readings).** -/
theorem common_mode_own (w : World) (d : Int) (i : Fin 3) :
    own (pushAll w d) i = own (moveAll w d) i := by
  simp [own, pushAll, moveAll]; omega

/-- **Common-mode blindness (cross readings).** Every one of the nine readings is the
    same in both worlds, so no rule computed from them can tell a common push from a
    real equal move of all three metals. Only the speed bound and the influence bound
    limit such a push; world metal prices are the only outside witness. -/
theorem common_mode_through (w : World) (d : Int) (i j : Fin 3) :
    through (pushAll w d) i j = through (moveAll w d) i j := by
  simp [through, own, ratio, pushAll, moveAll]; omega

/-- By contrast, a push on ONE chain shows in the market-implied readings: the reading of
    chain i through j does not include i's own push. -/
theorem single_push_visible (w : World) (d : Int) (i j : Fin 3) (hij : i ≠ j) :
    through { w with p := fun k => if k = i then w.p k + d else w.p k } i j = through w i j := by
  simp [through, own, ratio, Ne.symm hij]

/-! ## 8. Cost of an attack

  Each day, each chain has three readings: own payments (index 0) and through each
  partner (indices 1, 2). Corrupting reading r for one day costs `c r`:
    own payments : capital of at least 20·H held (theorem `capital_needed`)
    a market     : volume of at least 2/3 of the pair's daily honest volume at a wrong ratio.
  By `med3_outside_needs_two`, every day the result is pushed outside the honest band
  needs two corrupted readings. -/

/-- Cheapest way to corrupt two of three readings. -/
def cheapestPair (c0 c1 c2 : Nat) : Nat := min (c0 + c1) (min (c0 + c2) (c1 + c2))

/-- If on a day at least two readings are corrupted, that day's cost is at least the
    cheapest pair. -/
theorem day_cost (c0 c1 c2 : Nat) (b0 b1 b2 : Bool)
    (two : (b0 && b1) || (b0 && b2) || (b1 && b2)) :
    cheapestPair c0 c1 c2 ≤ (if b0 then c0 else 0) + (if b1 then c1 else 0) + (if b2 then c2 else 0) := by
  unfold cheapestPair
  cases b0 <;> cases b1 <;> cases b2 <;> simp at two ⊢ <;> omega

/-- Total cost over a list of attacked days. -/
def totalCost (c0 c1 c2 : Nat) : List (Bool × Bool × Bool) → Nat
  | [] => 0
  | (b0, b1, b2) :: ds =>
      (if b0 then c0 else 0) + (if b1 then c1 else 0) + (if b2 then c2 else 0) + totalCost c0 c1 c2 ds

def allPushed : List (Bool × Bool × Bool) → Prop
  | [] => True
  | (b0, b1, b2) :: ds => ((b0 && b1) || (b0 && b2) || (b1 && b2)) = true ∧ allPushed ds

/-- **Attack cost.** If S is pushed outside the honest band on n days (each such day needs
    two corrupted readings), the attacker pays at least n × the cheapest pair. -/
theorem attack_cost_lower (c0 c1 c2 : Nat) (ds : List (Bool × Bool × Bool))
    (h : allPushed ds) : ds.length * cheapestPair c0 c1 c2 ≤ totalCost c0 c1 c2 ds := by
  induction ds with
  | nil => simp [totalCost]
  | cons d ds ih =>
    obtain ⟨b0, b1, b2⟩ := d
    obtain ⟨h1, h2⟩ := h
    have hd := day_cost c0 c1 c2 b0 b1 b2 h1
    have hr := ih h2
    simp only [List.length_cons, totalCost, Nat.succ_mul]
    omega

/-- **More transactions, more protection.** The cheapest-pair cost scales exactly with
    the honest volume: if every reading's cost is multiplied by k (k times the payments
    and trade), so is the minimum cost of an attack. -/
theorem attack_cost_scales (k c0 c1 c2 : Nat) :
    cheapestPair (k * c0) (k * c1) (k * c2) = k * cheapestPair c0 c1 c2 := by
  unfold cheapestPair
  rw [← Nat.mul_add, ← Nat.mul_add, ← Nat.mul_add, Nat.mul_min_mul_left, Nat.mul_min_mul_left]

/-- Combined: over n attacked days, cost ≥ n × k × (cheapest pair at unit volume). -/
theorem attack_cost_volume (k c0 c1 c2 : Nat) (ds : List (Bool × Bool × Bool))
    (h : allPushed ds) :
    ds.length * (k * cheapestPair c0 c1 c2) ≤ totalCost (k * c0) (k * c1) (k * c2) ds := by
  rw [← attack_cost_scales]; exact attack_cost_lower _ _ _ ds h

/-- How many days a push of size Δ (log units) needs, from the speed bound:
    Δ ≤ n·ANCHOR + 2·BAND, so n ≥ (Δ − 2·BAND)/ANCHOR. -/
theorem days_needed (Δ : Int) (n : Nat) (h : Δ ≤ ANCHOR * n + 2 * BAND) :
    Δ - 2 * BAND ≤ ANCHOR * n := by omega

/-! ## 9. Convergence -/

/-- One reading with a share p/q of coin-priced value from shops that price from the
    metal coin: the error x (≥ 0, by symmetry) becomes x·(q−p)/q. -/
def nextErr (p q x : Nat) : Nat := x * (q - p) / q

theorem contraction_le (p q x : Nat) : nextErr p q x ≤ x := by
  unfold nextErr
  apply Nat.div_le_of_le_mul
  calc x * (q - p) ≤ x * q := Nat.mul_le_mul_left x (Nat.sub_le q p)
    _ = q * x := Nat.mul_comm x q

/-- **Convergence.** With any shops pricing from the metal coin (p ≥ 1), every reading
    strictly shrinks a nonzero error. With none (p = 0) the error is never reduced:
    the chain only hears itself. -/
theorem contraction_strict (p q x : Nat) (hp : 0 < p) (hpq : p ≤ q) (hx : 0 < x) :
    nextErr p q x < x := by
  unfold nextErr
  have hq : 0 < q := Nat.lt_of_lt_of_le hp hpq
  apply (Nat.div_lt_iff_lt_mul hq).mpr
  have : q - p < q := Nat.sub_lt hq hp
  calc x * (q - p) < x * q := Nat.mul_lt_mul_of_pos_left this hx
    _ = x * q := rfl

theorem contraction_none (q x : Nat) (hq : 0 < q) : nextErr 0 q x = x := by
  unfold nextErr; simp [Nat.mul_div_cancel x hq]

end ZenPeg
