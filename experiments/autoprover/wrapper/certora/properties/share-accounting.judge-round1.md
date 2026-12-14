VERDICT: REJECT

# share-accounting — judge, round 1

Reviewed: `certora/specs/share-accounting.spec`, confs `-p1`/`-p2`, `src/Wrapper.sol`, the property suite,
`property_rules.json`, the commentary, `invariants.spec` (md5 84de6bbb…, same as recorded for the final run;
all five relied-on facts VERIFIED in the accepted invariants unit), and the final run-3 verdicts and
counterexamples (p1 6e04a259…, p2 470513414…), read with `prover-cli --verdicts`. `validate-properties`
reports no error, and the tags match `property_rules`.

Run-3 status: 20 rules VERIFIED. The following are VIOLATED: donation×4, sandwichVictim×4,
sandwichFromNoShares{Wrap,Deposit}, holderCanAlways×2, othersCannotBlock×2 (8 methods),
depositorCanUnwrapMinted×2. Two rules ended in TIMEOUT: sandwichFromNoShares{Unwrap,Redeem}.

## 1. Code smells
No issue. The methods-block entries are all used. No require only prevents the revert of a non-`@withrevert`
call. I found no tautological assert. Dropping `allSharesAreBackedNoOverflow` was correct, and the reason given
is right: with vs ≥ 1, floor(S(V+1)/(S+vs)) ≤ V ⇔ S < S+vs. That rule would have been free-variable arithmetic
(criterion 7). The kept invariant goes through the contract's `previewUnwrap`. One limit should be noted: the
docs say an invariant expression that reverts discards its paths. So `allSharesAreBacked` says nothing about
states where `previewUnwrap(totalSupply())` overflows. That is harmless here, because the inequality is
arithmetic whenever the value is defined.

## 2. Guideline compliance
No issue. Each `lastReverted` is captured before any later contract call (`othersCannotBlock*`), and the
`ownCreditOverflow` operands are computed before the `@withrevert` call. A `@withrevert` return value is used
only under `!reverted` (`depositorLossBounded*`). The CVL functions end in `return`. The two parametric
properties use `method f`. CVL divisions are guarded by `requireDeploymentParametersSane` or by an earlier call
that reverts.

## 3. Precondition validity — FINDING
- `depositorCanUnwrapMintedWrap` and `depositorCanUnwrapMintedDeposit` have no `requireReachable(e.msg.sender)`.
  Both run-3 counterexamples start from states that a proven invariant rules out:
  - Deposit CEX: `balanceOf[0x8200]` = 2^255−2 while `totalSupply` = 0, which violates `balanceAtMostTotalSupply`.
    It also has vs = 2^256−1.
  - Wrap CEX: `balanceOf[0x5e4]` ≈ 2^256 while `totalSupply` = 0.

  The revert causes (S+vs overflow, V+1 overflow) do not depend on those balances, so the finding probably
  survives. But a finding has to be shown from a valid start state. The other liveness rules already
  `requireReachable`.
- Reachability of all findings (the generator's caveat). The finding is correct: no function credits `tBalance`
  or `assetBalance` from nothing, so in the literal contract every ledger stays zero. I accept the funded-ledger
  start state as a **modelling decision**, not a spec gap. The contract's own NatSpec (lines 5–9) says these
  ledgers stand in for an in-contract market and token. Adding an "all ledgers zero" invariant would trivialize
  every property. VERIFIED results are unaffected, because they over-approximate the start states.

  The decision is only stated in prose in the commentary. It must be recorded where it is used: at the top of
  the spec and on every finding in `property_rules`. Each finding also needs a minimal witness that respects
  conservation of the stand-in token, i.e. sum of `tBalance` ≤ 2^256−1. Several CEXs break that conservation:
  - `donationCannotZeroWrap`: 0xa0…+2^254+2^255 > 2^256.
  - `sandwichVictimWrap`.
  - `othersCannotBlockUnwrap/transferTokens`.

  Each finding needs one witness that does not.

## 4. Overconstrained inputs
No issue.
- `msg.sender != currentContract` is sound and justified: Wrapper contains no CALL of any kind, so it can never
  be msg.sender. It is load-bearing in `sharePriceNeverDecreases`, where a wrap by the wrapper would raise S
  with V unchanged.
- `ea != ev`, `eo != u`, `msg.value == 0`, `balanceOf(u) >= s`, and the post-call "adds t > 0" requires are all
  premises of the properties.
- `requireDeploymentParametersSane` is backed by a VERIFIED rule plus the Deployer premise in `application.json`.
- `othersCannotBlock*` re-require the invariants on the post-state. This is sound: the invariants are proven
  inductive, so a post-state that violates them comes from an unreachable pre-state.
- The extra requires in the narrower records (`balanceOf(attacker)==0`, the empty state) are labelled as
  narrower and are not counted as formalizing the property.

## 5. Trivializing or unfaithful models
No issue. There are no summaries and no external contracts, and every rule runs Wrapper's real code. The model
ledger is correctly empty. The funded-ledger start state is covered under criterion 3.

## 6. Manifest errors / expected-fail classification — FINDING
I re-derived every counterexample from the source formulas.

- **F1 (donation): genuine.** The empty-state witnesses check out.
  - Wrap, vs = 1: the attacker donates 12, then wraps 2 → 2·1/13 = 0. The victim wraps 8 → 8·1/15 = 0. Without
    the attack the victim would get 8·1/1 = 8.
  - Deposit, vs = 2, rate ∈ (4e18, 8e18]: the attacker wraps 10 → 20 shares, then donates 12 (V = 22).
    deposit(8) adds 1 tToken → 1·22/23 = 0. Without the attack it would be 1·2/1 = 2.

  The general rules `donationCannotZeroWrap/Deposit` assert `minted > 0` unconditionally, and their CEXs show
  no attacker causation:
  - Wrap CEX: S = 0, V ≈ 2^255, so the victim's wrap(8) mints 0 whatever the attacker does.
  - Deposit CEX: the price is about 8 tTokens per share and the victim adds 1 tToken.

  These rules are *stronger* than the property, which says the attacker's wrap or donation *makes* the call
  mint zero. Their violations are not evidence for this property. They show only that there is no `shares > 0`
  check.
- **F2 (sandwich): genuine only on the entry side, and misdescribed.**
  - `sandwichFromNoSharesDeposit` checks out: S = 0, V = 1, vs = 1, rate = 0.5e18. The attacker wraps 5 → 2
    shares. The victim's deposit(1) adds 2 tTokens and mints 0. The attacker unwraps 1 → 3 and keeps 1 share
    worth 3, so 6 back for 5 paid.
  - `sandwichVictimWrap` checks out: the attacker starts with 0 shares, wraps 3·2^252−1 → 1 share, and the
    victim's wrap of 2^252+1 mints 0. The attacker ends with 1 tToken of profit.

  Both entry-side witnesses are profit from the victim's under-mint, which is F1's root cause.

  `sandwichVictimDeposit`, `sandwichVictimUnwrap` and `sandwichVictimRedeem` are **not sandwiches**. The front
  run is a no-op (wrap(0)) or a loss (deposit(1) minting 0 shares), and the back run is a no-op or ordinary. The
  "profit" is the victim's rounding loss accruing to shares the attacker already held. That is exactly what
  `share_price_never_decreases` requires ("rounding always favors the remaining holders"), and
  `depositorLossBounded*` bound it by about one share's value. The two properties are in tension. These CEXs
  violate the strict wording and must be reported as passive accrual, not as a sandwich exploit.

  The commentary's account of VictimRedeem is factually wrong. In the CEX the victim receives a large asset
  amount, so the asset floor plays no part. The gain comes from the tToken floor in `previewUnwrap`: 2·3/4 = 1.5
  is floored to 1, which raises the attacker's 1 share from floor(0.75) = 0 to 1. The VictimWrap note ("the
  attacker holds shares") is also wrong: the attacker held 0 before the front run.

  The exit-side zero-share sandwich is exactly the case the two TIMEOUT rules would decide. Back-of-envelope:
  an exit loses < 1 tToken to rounding, so the attacker's share of that dust cannot lift its floored value
  above what it put in. The exit side may well be safe. It is currently **unproven**, not a finding.
- **F3 (overflow blocks exit): genuine, low severity.**
  - `othersCannotBlockUnwrap/transferTokens`: a donor raises V to 2^256−1, after which every unwrap/redeem
    reverts on V+1. Nothing else can lower V, so this is permanent.
  - `othersCannotBlockRedeem/unwrap`: S = 11, V = 3, vs = 1, rate ≈ 2^255. Another actor's unwrap(1) pays 0 and
    raises the victim's owed tTokens from 9·4/13 = 2 to 9·4/12 = 3. Then 3·rate overflows.
  - The `holder*RevertsOnlyOnOverflow` rules are VERIFIED, which confirms that overflow is the only other
    revert cause.

  Every witness needs totals near 2^256, products ≥ 2^256, or absurd deployer parameters (vs ≈ 2^255 or
  2^256−1, rate ≈ 2^255). The generator's severity statement is correct.

## 7. Meaningful contract interaction
No issue. Every assert compares contract outputs or contract storage, read through `unwrapValue` /
`accountValue`, which call the contract's view functions.

## 8. Property coverage — FINDING
- **previews_match_execution:** only the lower bound is checked. A preview is a quote that integrators act on,
  and the checklist requires both sides to be bounded, or a commentary note on why one side is harmless. The
  commentary says nothing. A preview that under-quotes would pass, so any `minOut`/limit logic built on a
  previewRedeem/previewUnwrap valuation is unchecked. In this code execution equals the preview, so equality
  should verify cheaply.
- **donation_cannot_zero_a_deposit:** in non-empty states the property is not faithfully formalized, because the
  general rules leave out the causal clause (see 6). Only the empty-state specialisations formalize it.
- **holder_can_always_exit, clause 2 (sequence):** a single prior call `f` stands in for "any prior sequence".
  This is acceptable only through an induction argument from an arbitrary reachable start, and that argument
  is not written down. It is moot here, because both clauses are VIOLATED. Clause 1 holding in every reachable
  state would imply clause 2.
- **sandwich_is_unprofitable:** the strict rules are correct formalizations. Their findings record is not
  (see 6).
- The other properties are faithful to their full text: `sharePriceNeverDecreases` (all methods, the exact
  cross-multiplied formula), all five round-trip clauses with their exact bounds, `depositorLossBounded*` (the
  bound comes from the property itself, t = V'−V, and the algebra is checked), and
  `shareOperationsOnlyAffectCaller`.

## Required changes
1. **previews:** add the upper side for all four previews, i.e. assert `== quoted` for the return value and the
   balance delta, or a separate `<=` rule. Alternatively, write a commentary justification for why under-quoting
   is harmless. Re-run.
2. **donation:** add causal rules for wrap and deposit. Snapshot `init`. Run the victim's call `at init` without
   the attack and require it minted > 0 and added > 0. Then run attack + victim from `init` and assert minted
   > 0. Map the property to these rules and to the FromEmpty rules. Keep `donationCannotZero{Wrap,Deposit}`, if
   at all, as stronger records ("no zero-share mint at all"), not as formalizations of this property.
3. **depositorCanUnwrapMinted{Wrap,Deposit}:** add `requireReachable(e.msg.sender)`. Re-run, and re-classify
   from the new CEX. Use `depositorLossBounded*` the same way, for consistency.
4. **F2 record** (commentary + `property_rules`):
   - Re-label `sandwichVictim{Deposit,Unwrap,Redeem}` as "strict wording violated by passive rounding accrual to
     pre-held shares; front run is a no-op or loss; in tension with share_price_never_decreases", not as a
     sandwich exploit.
   - Correct the VictimRedeem and VictimWrap descriptions.
   - State that the genuine sandwich profit is entry-side and shares F1's root cause.
   - Record the exit-side zero-share sandwich as UNPROVEN.
   - Try to get a verdict on `sandwichFromNoShares{Unwrap,Redeem}`, e.g. split per front-run `kind` and per
     back-run choice, which is the principled scope reduction not yet tried. If that fails, drop them or send
     them to the resolver. Completion (b) does not let a TIMEOUT rule ride along unresolved.
5. **Reachability decision:**
   - Put the funded-ledger modelling decision in a comment at the top of the spec and on every expected-fail
     entry in `property_rules`.
   - For each finding (F1, F2, F3), give one witness whose ledgers respect tToken conservation
     (Σ tBalance ≤ 2^256−1). F1 and F2 already have small ones. For F3, state the conserving scenario, e.g. a
     single donor holding 2^256−1−V.
6. **holder_can_always_exit, clause 2:** write the induction argument in the commentary.
