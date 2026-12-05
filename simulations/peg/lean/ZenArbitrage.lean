/-
  ZenArbitrage.lean — machine-checked arbitrage theorems for Zen.

  Author: Justus L. Ludovic (drafted with Claude).
  Lean 4 core only. Checked with Lean 4.15.0:  lean ZenArbitrage.lean

  Values are integers in fixed-point log units (1 unit = 1/10,000 of a natural log), so a
  difference of values is a percentage gap, and costs are round-trip costs in the same units.

    A. No-arbitrage band   : if no single link offers a profit beyond its round-trip cost,
                             two places joined by a path differ by at most the path's total
                             cost.                                              [band_path]
    B. Printing band       : if neither printing nor melting a coin is profitable, the
                             coin's value lies between melt value and printing cost.
                                                                               [printing_band]
    B'. Physical anchor    : the digital coin is then within (swap cost + printing/melting
                             costs) of the metal — so a push on all three digital coins
                             together, invisible to chain data, is still bounded by the
                             physical coins.                                   [digital_anchored]
    C. Attack cost         : if arbitrage volume grows with the gap beyond cost (V = D·e),
                             holding a gap of at least Δ for T days transfers at least
                             T·D·(Δ−c)² from the attacker to arbitrageurs.    [attack_cost]
    C'. Scaling            : that bound grows in proportion to trade depth D. [attack_cost_depth]
-/

namespace ZenArbitrage

/-! ## A. No-arbitrage band along a path -/

/-- A link between two places, with the values there and the round-trip cost. -/
structure Link where
  a : Int      -- value of the unit at the start (log units)
  b : Int      -- value at the end
  c : Int      -- round-trip cost of trading along the link

/-- No profitable trade on a link: the gap is within the cost, both ways. -/
def NoArb (l : Link) : Prop := l.a - l.b ≤ l.c ∧ l.b - l.a ≤ l.c

/-- A path is a list of links that join end to start. -/
def Joined : List Link → Prop
  | [] => True
  | [_] => True
  | l1 :: l2 :: ls => l1.b = l2.a ∧ Joined (l2 :: ls)

def startV : List Link → Int
  | [] => 0
  | l :: _ => l.a

def endV : List Link → Int
  | [] => 0
  | [l] => l.b
  | _ :: ls => endV ls

def totalCost : List Link → Int
  | [] => 0
  | l :: ls => l.c + totalCost ls

def AllNoArb : List Link → Prop
  | [] => True
  | l :: ls => NoArb l ∧ AllNoArb ls

/-- **Theorem A.** Along any path of links on which no single trade is profitable, the
    values at the two ends differ by at most the total round-trip cost of the path. -/
theorem band_path (ls : List Link) (hne : ls ≠ []) (hj : Joined ls) (h : AllNoArb ls) :
    startV ls - endV ls ≤ totalCost ls ∧ endV ls - startV ls ≤ totalCost ls := by
  induction ls with
  | nil => exact absurd rfl hne
  | cons l ls ih =>
    cases ls with
    | nil =>
      simp only [AllNoArb, NoArb] at h
      simp only [startV, endV, totalCost]
      omega
    | cons l2 ls2 =>
      obtain ⟨hl, hrest⟩ := h
      obtain ⟨hjoin, hjrest⟩ := hj
      have := ih (by simp) hjrest hrest
      simp only [NoArb] at hl
      simp only [startV, endV, totalCost] at *
      omega

/-! ## B. Printing band, and the physical anchor -/

/-- Anyone may print a coin: profitable when the coin is worth more than its metal plus
    the cost of printing. -/
def printProfitable (coin metal printCost : Int) : Prop := coin > metal + printCost
/-- Anyone may melt a coin: profitable when the coin is worth less than its metal minus
    the loss in melting. -/
def meltProfitable (coin metal meltLoss : Int) : Prop := coin < metal - meltLoss

/-- **Theorem B.** If neither printing nor melting is profitable, the coin's value lies
    between its melt value and its printing cost. -/
theorem printing_band (coin metal printCost meltLoss : Int)
    (np : ¬ printProfitable coin metal printCost) (nm : ¬ meltProfitable coin metal meltLoss) :
    metal - meltLoss ≤ coin ∧ coin ≤ metal + printCost := by
  unfold printProfitable at np; unfold meltProfitable at nm; omega

/-- **Theorem B'.** If, in addition, swapping physical for digital coins at par is not
    profitable beyond the swap cost, the digital coin's value is within
    swap cost + printing cost (above) or swap cost + melting loss (below) of the metal.
    This bounds even a push on all three digital coins together, which no rule computed
    from chain data alone can detect. -/
theorem digital_anchored (digital coin metal printCost meltLoss swap : Int)
    (np : ¬ printProfitable coin metal printCost) (nm : ¬ meltProfitable coin metal meltLoss)
    (ns : digital - coin ≤ swap ∧ coin - digital ≤ swap) :
    metal - meltLoss - swap ≤ digital ∧ digital ≤ metal + printCost + swap := by
  have := printing_band coin metal printCost meltLoss np nm
  omega

/-! ## C. Cost of holding a gap against arbitrage -/

/-- On a day with gap g and round-trip cost c, arbitrageurs trade D·(g−c) and earn (g−c)
    on each unit, all of it lost by whoever holds the gap open. -/
def dayLoss (D c g : Nat) : Nat := D * (g - c) * (g - c)

def totalLoss (D c : Nat) : List Nat → Nat
  | [] => 0
  | g :: gs => dayLoss D c g + totalLoss D c gs

def AllAtLeast (Δ : Nat) : List Nat → Prop
  | [] => True
  | g :: gs => Δ ≤ g ∧ AllAtLeast Δ gs

theorem dayLoss_ge (D c g Δ : Nat) (h : Δ ≤ g) : D * (Δ - c) * (Δ - c) ≤ dayLoss D c g := by
  unfold dayLoss
  have e : Δ - c ≤ g - c := Nat.sub_le_sub_right h c
  exact Nat.mul_le_mul (Nat.mul_le_mul_left D e) e

/-- **Theorem C.** Holding the gap at least Δ for T days costs the attacker at least
    T·D·(Δ−c)²: linear in time and in trade depth, quadratic in the gap beyond cost. -/
theorem attack_cost (D c Δ : Nat) (gs : List Nat) (h : AllAtLeast Δ gs) :
    gs.length * (D * (Δ - c) * (Δ - c)) ≤ totalLoss D c gs := by
  induction gs with
  | nil => simp [totalLoss]
  | cons g gs ih =>
    obtain ⟨h1, h2⟩ := h
    have hd := dayLoss_ge D c g Δ h1
    have hr := ih h2
    simp only [List.length_cons, totalLoss, Nat.succ_mul]
    omega

/-- **Theorem C'.** With k times the trade depth, the minimum cost is k times larger. -/
theorem attack_cost_depth (k D c Δ : Nat) :
    (k * D) * (Δ - c) * (Δ - c) = k * (D * (Δ - c) * (Δ - c)) := by
  rw [Nat.mul_assoc k D, Nat.mul_assoc k]

/-- A gap within the round-trip cost costs nothing to hold: arbitrage starts only beyond c. -/
theorem no_cost_within_band (D c g : Nat) (h : g ≤ c) : dayLoss D c g = 0 := by
  unfold dayLoss; rw [Nat.sub_eq_zero_of_le h]; simp

end ZenArbitrage
