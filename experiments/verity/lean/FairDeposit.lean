/-
Experiment 1 in Verity/Lean: property 3, F2's `fairDeposit` rule.

The rule (`FairDepositRule`): in every reachable state, a deposit gets shares worth at least
`assets - 10`. Stated over the share-pricing formulas of `wrapper/src/WrapperModel.sol` with
decimals offset 0, copied by hand as in `RoundTrip.lean`.

Results, like Certora's calibration on the vulnerable code (V0) and the fix (V1):
  vulnerable_violates_fairDeposit:  V0 violates the rule, with a counterexample proved reachable.
  fixed_satisfies_fairDeposit:      V1 (backing tracked in storage) satisfies the rule in every
                                    reachable state, token transfers to the wrapper included.
  reachable_S_le_V:                 in V0, shares <= backing in every reachable state, so
                                    counterexamples with more shares than backing (like F2's
                                    witness) cannot occur.

How the bug was found, without supplying the attack:
  1. The model lists every way the state can change: the contract's public functions, plus a
     plain token transfer to the wrapper's address, which any token holder can always make.
  2. Natural proof plan: deposits are priced exactly when shares = backing, so try to prove that
     invariant by induction. Every case closes except the token transfer, where Lean is left with
       ih : st.S = st.V
       ⊢ st.S = st.V + d
     which is false for any d > 0. That stuck case is the alarm: it points at the cause.
  3. What does hold is only shares <= backing (`reachable_S_le_V`). Asked whether that is enough,
     Lean's random tester `plausible` returned, unprompted:
       Found a counter-example!  S := 0, V := 52, a := 51   (51 ≤ 10 does not hold)
  4. That state is reachable (one token transfer into the empty wrapper), so the alarm is real.
     `vulnerable_violates_fairDeposit` turns it into a theorem.

Scope: offset 0, a fixed market rate, no interest; the formulas are not yet linked to the imported
contract by a bridge theorem.

Run inside the Verity checkout with `lake env lean lean/FairDeposit.lean`.
-/
import Mathlib.Tactic

namespace Wrapper.Fair

/-- Wrapper state: S = share supply (`totalSupply`), V = wrapper's tToken balance
(`totalVaultShares()`). -/
structure State where
  S : Nat
  V : Nat

def empty : State := ⟨0, 0⟩

/-! ## The model contract's formulas, offset 0 (one virtual share) -/

/-- `previewWrap`: shares = floor(t * (S + 1) / (V + 1)) -/
def previewWrap (st : State) (t : Nat) : Nat := t * (st.S + 1) / (st.V + 1)

/-- `previewUnwrap`: tTokens = floor(s * (V + 1) / (S + 1)) -/
def previewUnwrap (st : State) (s : Nat) : Nat := s * (st.V + 1) / (st.S + 1)

/-- `wrap(t)`: new state and shares minted. -/
def wrap (st : State) (t : Nat) : State × Nat :=
  let s := previewWrap st t
  (⟨st.S + s, st.V + t⟩, s)

/-- `unwrap(s)`: new state and tTokens paid out. -/
def unwrap (st : State) (s : Nat) : State × Nat :=
  let t := previewUnwrap st s
  (⟨st.S - s, st.V - t⟩, t)

/-- `transferTokens(wrapper, d)`: someone sends `d` tTokens to the wrapper. Backing grows, no
shares are minted. (Transfers between other addresses leave (S, V) unchanged.) -/
def transferIn (st : State) (d : Nat) : State := ⟨st.S, st.V + d⟩

/-- tTokens the market mints for `a` assets at rate `r` (1e18-scaled). -/
def minted (r a : Nat) : Nat := a * 10 ^ 18 / r

/-- Right after depositing `a` assets at rate `r` into state `st`: what the new shares are
worth in assets (`previewRedeem(shares)`). `deposit` prices the shares on the minted tTokens
(`previewDeposit`), which is `wrap` at the state level. -/
def depositWorth (r : Nat) (st : State) (a : Nat) : Nat :=
  let w := wrap st (minted r a)
  previewUnwrap w.1 w.2 * r / 10 ^ 18

/-! ## Every way the state can change, and reachable states -/

/-- One transaction, as it changes (S, V). `deposit` is a wrap of the minted tTokens and `redeem`
an unwrap; burning needs `s ≤ S` (the caller holds the shares). -/
inductive Step : State → State → Prop
  | wrapTx (st : State) (t : Nat) : Step st (wrap st t).1
  | unwrapTx (st : State) (s : Nat) (hs : s ≤ st.S) : Step st (unwrap st s).1
  | depositTx (st : State) (r a : Nat) : Step st (wrap st (minted r a)).1
  | redeemTx (st : State) (s : Nat) (hs : s ≤ st.S) : Step st (unwrap st s).1
  | transferInTx (st : State) (d : Nat) : Step st (transferIn st d)

/-- States reachable from deployment (the empty wrapper) by any sequence of transactions. -/
inductive Reachable : State → Prop
  | init : Reachable empty
  | step {st st' : State} : Reachable st → Step st st' → Reachable st'

/-! ## The rule -/

/-- F2's `fairDeposit` rule (ε = 10): in every reachable state, a deposit of `a` assets at rate
`r` gets shares worth at least `a − 10` (`previewRedeem(shares) ≥ assets − EPSILON`).

Differences from the CVL rule:
  - only states reachable from deployment, where Certora starts from any state satisfying the
    rule's requires. Without it the rule is false even on the fix (V1's false alarm);
  - `r < 1e19`: F2 allowed rates up to 2^100. Above 1e19 the market's own mint rounding loses
    more than 10 (rate 1e20: 99 assets mint 0 tTokens), so the rule fails on any wrapper. -/
def FairDepositRule (reachable : State → Prop) : Prop :=
  ∀ st, reachable st → ∀ r a, 0 < r → r < 10 ^ 18 * 10 → a ≤ depositWorth r st a + 10

/-! ## Vulnerable code: shares never exceed backing -/

/-- A wrap keeps S ≤ V: with S ≤ V it mints at most t shares for t tTokens. -/
theorem wrap_preserves {st : State} (h : st.S ≤ st.V) (t : Nat) :
    (wrap st t).1.S ≤ (wrap st t).1.V := by
  simp only [wrap, previewWrap]
  have hs : t * (st.S + 1) / (st.V + 1) ≤ t := by
    apply Nat.div_le_of_le_mul
    nlinarith [Nat.mul_le_mul_left t h]
  generalize t * (st.S + 1) / (st.V + 1) = s at hs ⊢
  omega

/-- An unwrap keeps S ≤ V: it pays out at most the burned shares plus the surplus backing. -/
theorem unwrap_preserves {st : State} (h : st.S ≤ st.V) (s : Nat) (hs : s ≤ st.S) :
    (unwrap st s).1.S ≤ (unwrap st s).1.V := by
  obtain ⟨S, V⟩ := st
  simp only [unwrap, previewUnwrap] at h hs ⊢
  obtain ⟨e, rfl⟩ := Nat.exists_eq_add_of_le h      -- V = S + e (e = surplus backing)
  obtain ⟨f, rfl⟩ := Nat.exists_eq_add_of_le hs     -- S = s + f (f = shares left)
  have hu : s * (s + f + e + 1) / (s + f + 1) ≤ s + e := by
    apply Nat.div_le_of_le_mul
    nlinarith [Nat.zero_le (f * e), Nat.zero_le e]
  generalize s * (s + f + e + 1) / (s + f + 1) = u at hu ⊢
  omega

/-- In every reachable state of the vulnerable code, shares never exceed backing. -/
theorem reachable_S_le_V {st : State} (h : Reachable st) : st.S ≤ st.V := by
  induction h with
  | init => simp [empty]
  | @step st st' _ hstep ih =>
    cases hstep with
    | wrapTx t => exact wrap_preserves ih t
    | unwrapTx s hs => exact unwrap_preserves ih s hs
    | depositTx r a => exact wrap_preserves ih _
    | redeemTx s hs => exact unwrap_preserves ih s hs
    | transferInTx d => simp only [transferIn]; omega

/-- So any state with more shares than backing is unreachable. -/
theorem unreachable_of_V_lt_S {st : State} (h : st.V < st.S) : ¬ Reachable st :=
  fun hr => absurd (reachable_S_le_V hr) (by omega)

/-! ## Vulnerable code: the rule is violated -/

/-- `plausible`'s counterexample is reachable: one token transfer of 52 into the empty wrapper
gives 0 shares and 52 tokens of backing; a 51-asset deposit at rate 1:1 then gets shares worth 0. -/
theorem counterexample_reachable :
    Reachable ⟨0, 52⟩ ∧ depositWorth (10 ^ 18) ⟨0, 52⟩ 51 = 0 :=
  ⟨Reachable.step Reachable.init (Step.transferInTx empty 52), by decide⟩

/-- VULNERABLE CODE: F2's rule is violated, with a counterexample proved reachable. -/
theorem vulnerable_violates_fairDeposit : ¬ FairDepositRule Reachable := by
  intro hrule
  obtain ⟨hreach, hworth⟩ := counterexample_reachable
  have := hrule ⟨0, 52⟩ hreach (10 ^ 18) 51 (by positivity) (by norm_num)
  omega

/-! ## Fixed code (V1): the rule holds

V1 prices shares from a backing counter in storage, updated only by wrap, unwrap, deposit and
redeem. A token transfer to the wrapper raises its raw balance but not the counter, so in the
(S, V) model, with V the tracked backing, it changes nothing. -/

theorem previewUnwrap_balanced {st : State} (h : st.S = st.V) (s : Nat) :
    previewUnwrap st s = s := by
  simp only [previewUnwrap, h]
  exact Nat.mul_div_cancel s (Nat.succ_pos _)

/-- With S = V, a wrap mints exactly t shares and keeps S = V. -/
theorem wrap_balanced {st : State} (h : st.S = st.V) (t : Nat) :
    (wrap st t).1.S = (wrap st t).1.V ∧ (wrap st t).2 = t := by
  simp [wrap, previewWrap, h, Nat.mul_div_cancel t (Nat.succ_pos st.V)]

/-- With S = V, an unwrap pays exactly s tTokens and keeps S = V. -/
theorem unwrap_balanced {st : State} (h : st.S = st.V) (s : Nat) :
    (unwrap st s).1.S = (unwrap st s).1.V := by
  simp only [unwrap, previewUnwrap_balanced h, h]

inductive StepV1 : State → State → Prop
  | wrapTx (st : State) (t : Nat) : StepV1 st (wrap st t).1
  | unwrapTx (st : State) (s : Nat) (hs : s ≤ st.S) : StepV1 st (unwrap st s).1
  | depositTx (st : State) (r a : Nat) : StepV1 st (wrap st (minted r a)).1
  | redeemTx (st : State) (s : Nat) (hs : s ≤ st.S) : StepV1 st (unwrap st s).1
  | transferInTx (st : State) (d : Nat) : StepV1 st st   -- the tracked backing ignores it

inductive ReachableV1 : State → Prop
  | init : ReachableV1 empty
  | step {st st' : State} : ReachableV1 st → StepV1 st st' → ReachableV1 st'

/-- In V1, shares = tracked backing in every reachable state, token transfers included.
(The same induction as the attempt on V0, which got stuck at the transfer case.) -/
theorem reachableV1_balanced {st : State} (h : ReachableV1 st) : st.S = st.V := by
  induction h with
  | init => rfl
  | @step st st' _ hstep ih =>
    cases hstep with
    | wrapTx t => exact (wrap_balanced ih t).1
    | unwrapTx s _ => exact unwrap_balanced ih s
    | depositTx r a => exact (wrap_balanced ih _).1
    | redeemTx s _ => exact unwrap_balanced ih s
    | transferInTx d => exact ih

/-- The market's two roundings lose at most `r / q + 1`: with m = floor(a·q/r),
floor(m·r/q) ≥ a − (r/q + 1). -/
theorem fair_bound (a r q : Nat) (hr : 0 < r) (hq : 0 < q) :
    a ≤ (a * q / r) * r / q + r / q + 1 := by
  have e1 := Nat.div_add_mod (a * q) r
  have l1 := Nat.mod_lt (a * q) hr
  generalize a * q / r = m at e1 ⊢
  have e2 := Nat.div_add_mod (m * r) q
  have l2 := Nat.mod_lt (m * r) hq
  generalize m * r / q = w at e2 ⊢
  have e3 := Nat.div_add_mod r q
  have l3 := Nat.mod_lt r hq
  generalize r / q = c at e3 ⊢
  generalize a * q % r = x1 at e1 l1
  generalize m * r % q = x2 at e2 l2
  generalize r % q = x3 at e3 l3
  -- e1 : r * m + x1 = a * q,  e2 : q * w + x2 = m * r,  e3 : q * c + x3 = r
  have key : a * q < (w + c + 2) * q := by nlinarith
  have := Nat.lt_of_mul_lt_mul_right key
  omega

/-- When S = V the wrapper prices exactly; only the market's two roundings lose value. -/
theorem fair_deposit_of_balanced {st : State} (h : st.S = st.V) (r a : Nat) (hr : 0 < r) :
    a ≤ depositWorth r st a + r / 10 ^ 18 + 1 := by
  have hw := wrap_balanced h (minted r a)
  simp only [depositWorth]
  rw [hw.2, previewUnwrap_balanced hw.1]
  exact fair_bound a r (10 ^ 18) hr (by positivity)

/-- FIXED CODE: F2's rule holds in every reachable state, token transfers included. -/
theorem fixed_satisfies_fairDeposit : FairDepositRule ReachableV1 := by
  intro st hst r a hr hr10
  have hfair := fair_deposit_of_balanced (reachableV1_balanced hst) r a hr
  have hc : r / 10 ^ 18 < 10 := Nat.div_lt_of_lt_mul hr10
  generalize r / 10 ^ 18 = c at hfair hc
  omega

end Wrapper.Fair

#print axioms Wrapper.Fair.reachable_S_le_V
#print axioms Wrapper.Fair.vulnerable_violates_fairDeposit
#print axioms Wrapper.Fair.fixed_satisfies_fairDeposit
