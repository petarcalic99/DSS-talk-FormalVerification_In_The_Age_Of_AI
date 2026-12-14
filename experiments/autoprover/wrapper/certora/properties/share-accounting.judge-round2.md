VERDICT: REJECT

# share-accounting — judge, round 2

## What I reviewed

Files:
- the spec `certora/specs/share-accounting.spec`, saved 14:37:52, before run 6 was submitted;
- confs `-p1` and `-p2`;
- `src/Wrapper.sol`;
- the property suite, `property_rules.json` and the commentary;
- the round-1 verdict;
- `invariants.spec`. Its md5 is 84de6bbb…, the same as recorded, and the invariants unit is ACCEPTED.

I also read the run-6 verdicts and every counterexample with `prover-cli --verdicts`:
- p1: a15a5edf…
- p2: 8a70db55…

`validate-properties` reports no error or warning. The tags match `property_rules`.

**Run 6 is clean as a completion run.** Every rule in the spec has a result: 21 VERIFIED, 15 VIOLATED, and no TIMEOUT, ERROR or SANITY_FAILED (`rule_sanity: basic`).
- p1 VERIFIED:
  - `allSharesAreBacked`;
  - `sharePriceNeverDecreases` (17/17);
  - the 5 `roundTrip*` rules;
  - `depositorLossBounded*`;
  - `holder*RevertsOnlyOnOverflow`;
  - `shareOperationsOnlyAffectCaller`;
  - `preview{Wrap,Deposit}Matches`.
- p1 VIOLATED:
  - `depositorCanUnwrapMinted*`;
  - `holderCanAlways*`;
  - `othersCannotBlockUnwrap` (3 of 17 methods);
  - `othersCannotBlockRedeem` (5 of 17).
- p2 VERIFIED:
  - `preview{Unwrap,Redeem}Matches`;
  - the 4 `sandwichFromNoShares*_Donate_*` rules.
- p2 VIOLATED:
  - `sandwichVictim*` (4 rules);
  - `sandwichFromNoShares{Wrap,Deposit}`;
  - `donationCannotZero*` (4 rules).

Every VIOLATED rule is marked expected-to-fail and shows its violation in this run.

## Round-1 required changes: status

| # | Item | Status |
|---|---|---|
| 1 | Previews | **Done.** All four assert equality on the return value and on the balance change. All are VERIFIED. |
| 2 | Causal donation rules | **Done.** The rules are correct (see criterion 6). |
| 3 | `requireReachable` in `depositor*` | **Done.** It is in all four rules. The new counterexamples start from valid states. |
| 4 | F2 record | **Mostly done.** Re-labelling, the VictimRedeem/VictimWrap descriptions and the record of the exit side as UNPROVEN are all done. A new factual error appeared in the `sandwichFromNoSharesDeposit` record (criterion 6). |
| 5 | Reachability decision and conserving witnesses | **Done.** It is at the top of the spec, on every expected-fail entry, and in `requireTTokenConservation`. |
| 6 | Induction argument | **Done, and the argument is sound.** It relies on the first call that blocks the exit. The single-call rule starts from an arbitrary reachable state. `balanceOf[u]` is preserved because of `shareOperationsOnlyAffectCaller` and because `transferTokens` never writes `balanceOf`. |

## 1. Code smells
No issue.
- Every methods-block entry is used.
- No `require` only prevents a revert of a non-`@withrevert` call.
- No assert is tautological. The preview equality rules compare the external quote with what execution actually does, which is a real check.
- The blank lines left where the removed rules were (spec lines 509–512 and 535–538) are cosmetic.

## 2. Guideline compliance
No issue.
- `lastReverted` is read immediately, and the overflow operands are computed before every `@withrevert` call.
- No `@withrevert` return value is used on the revert path.
- Every CVL function ends in `return`.
- `method f` is a rule parameter.
- The `storage init = lastStorage` / `at init` pattern follows `statements.html`/`rules.html`. The causal donation rules reset to `init` on the first attack call of each branch, and they read `V0` before the snapshot is left.

## 3. Precondition validity
No blocking issue. All findings now start from states that satisfy the proven invariants plus conservation.

One observation on reachability of callers. The spec relies on "Wrapper is never msg.sender" elsewhere, but `holderCanAlways*` and `othersCannotBlock*` do not exclude it. Two per-method counterexamples use the wrapper as an actor:
- `othersCannotBlockUnwrap/wrap(uint256)`: u = Wrapper.
- `othersCannotBlockRedeem/deposit(uint256)`: eo = Wrapper.

These caller states are impossible. The finding survives anyway:
- The overflow of V+1 in `previewUnwrap` does not depend on who calls.
- The other instances of both rules have ordinary accounts as callers (`deposit`, and `wrap`/`unwrap`/`redeem`, respectively).
- The hand witness in `property_rules` ("another actor wraps all 204 tTokens") is valid for any u ≠ wrapper.

So this is a record item (required change 4), not a reason to re-run.

## 4. Overconstrained inputs
No blocking issue. Point (3) of the brief: `requireTTokenConservation` is **correctly labelled and justified**.
- It is called a modelling assumption, not a proven invariant, in:
  - the spec header;
  - its own comment ("not a proven invariant: Wrapper itself never bounds the sum");
  - its `require` reason;
  - `trust_assumptions` in `property_rules`;
  - the commentary.
- **Basis.** It rests on the contract's own NatSpec: the ledgers stand in for a token. Balances of one token with a uint256 supply cannot sum past 2^256−1, and a real mint reverts on supply overflow.
- **Direction.** It bounds only the accounts involved plus the wrapper. That is weaker than conservation over the whole ledger, so the assumption is sound in that direction.

One imprecision, not blocking. `othersCannotBlock*` re-require `requireReachable2` on the post-state, and the comment there says "the invariants hold again". Conservation is not inductive in this model: `deposit` mints into `tBalance[this]`. The paths it drops are those where another actor's `deposit` pushes the sum past 2^256−1, which a real token's mint would reject.

It hides nothing here:
- An `unwrap`, `wrap` or `transferTokens` by the other actor moves tTokens between accounts and never raises the sum. A `redeem` by the other actor burns tTokens and only lowers it. So no path of a VERIFIED instance is dropped.
- The `deposit` instance is VIOLATED anyway.

The comment should still say why conservation holds on the post-state (required change 5).

The other `require`s are unchanged from round 1 and were accepted there:
- msg.sender ≠ wrapper;
- the distinct-actor premises;
- `msg.value == 0`;
- `balanceOf(u) ≥ s`;
- `requireDeploymentParametersSane`;
- the narrower records, labelled as narrower.

In the donation rules, `require mintedAlone > 0 && added > 0` is the property's own causal scenario ("make the victim's call … mint zero"). It is not an exclusion.

## 5. Trivializing or unfaithful models
No issue. The rules use no summaries and no external contracts, and they run Wrapper's real code. The model ledger is correctly empty. The funded-ledger and conservation model is covered under criteria 3 and 4.

## 6. Manifest errors / expected-fail classification — FINDING
I re-derived the witnesses below from the source formulas:
- `previewWrap` = floor(t(S+vs)/(V+1));
- `previewUnwrap` = floor(s(V+1)/(S+vs));
- `deposit` adds floor(a·1e18/r).

### F1 (donation zero-mint): genuine and causal. Classification is correct.

**`donationCannotZeroWrap`, run 6.** The trace omits vs, so I solved for it.
- The start state is V = 2^254−2, with victim 225 and attacker 165 tTokens. It conserves.
- The victim's wrap(4) alone mints 1. That gives 4·X/(2^254−1) ≥ 1, where X = S+vs.
- The attack donates 7, then wraps 13 and mints 3. That gives 3 ≤ 13X/(2^254+6) < 4.
- After the attack, the victim's wrap(4) at V = 2^254+18 mints 0. That gives 4·(X+3) < 2^254+19.
- Together these force X ∈ {2^252, 2^252+1}. Then 13·2^252/(2^254+6) = 3.25, which floors to 3. Consistent.

The attack causes the zero mint, and `at` is used correctly.

**`donationCannotZeroDeposit`.** I checked the run-4 small witness:
- Start: V = 1, S+vs = 2, rate ∈ (5e18/3, 2.5e18].
- The victim's deposit(5) alone adds 2 tTokens and mints 2·2/2 = 2.
- The attacker wraps 7 and gets 7·2/2 = 7 shares. Then S+vs = 9. It donates 12, so V = 20.
- The victim's deposit then adds 2 and mints 2·9/21 = 0.

The run-6 counterexample, at V ≈ 2^249.1 and S = 28, sits on the same knife edge: 4.5e18·(28+vs) lies within 18 of V+1.

**`…WrapFromEmpty`, run 6.**
- The attacker donates 12, then wraps 4: 4·vs/13 = 0 when vs ≤ 3. Then V = 16.
- The victim's wrap(8) mints 8·vs/17 = 0 when vs ≤ 2. Without the attack it mints 8·vs.

Correct. One error in the record: the commentary has the holdings the wrong way round. The trace's `requireReachable2(ev, ea)` gives the **victim** 169 tTokens and the **attacker** 111.

**`…DepositFromEmpty`, run 6.**
- The attacker wraps 2^256−8, which mints 1:1, then donates 6. Then V = 2^256−2.
- The victim's deposit(3) adds 1 tToken and mints 1·(2^256−8+vs)/(2^256−1) = 0.

This holds because the trace forces vs < 7. Without the attack the deposit would mint vs ≥ 1.

### F2 (sandwich): mostly correct. One record is factually wrong.

The `sandwichVictim*` rules are passive accrual. I verified the classification:
- **VictimWrap.** Start: S = 2, vs = 1, V = 1.5e18, rate = 2, and the attacker holds 2 shares. Its deposit(1) adds 5e17 tTokens and mints 0. The victim's wrap mints 4, where (3.25e18+3)·3/(2e18+1) = 4.875. The attacker's value goes from 3e18+10 to 3e18+12.
  - Without the front run, the attacker would gain more: 2·(4.75e18+4)/9 ≈ 1.056e18 per pair of shares. So the front run is a net loss, and the gain is accrual to shares it already held.
- **VictimRedeem.** Start: S = 17, V = 4, vs = 1, rate = 1. The victim's redeem(5) gets floor(25/18) = 1 tToken, which is 0 assets. The attacker redeems 1 share for 0. Its 6 shares are then worth floor(6·4/12) = 2, against floor(7·5/18) = 1 before.
  - In exact terms the gain is 2.0 − 1.94 tTokens. The rest is the floor in the attacker's own valuation, which the property's "redeemable value" makes legitimate.
- **VictimUnwrap.** The rate is about 7e18, so the front run deposit(2) adds 0 tTokens. The victim gets floor(2·5/7) = 1. The attacker gets floor(3·4/5) = 2 and keeps 1 share worth 1. Value goes from 4r + 2e18 to 5r.
- **VictimDeposit.** The front run is wrap(0) and the back run is redeem(0). The victim's deposit adds 1 tToken and mints 1, and the attacker's floored value rises by 1. Passive accrual is correct here too, but `property_rules` gives only "see commentary", and the commentary has no VictimDeposit witness.

`sandwichFromNoSharesWrap`, run 6, is genuine and is a zero mint:
- Start: S = 0, vs = 2, V ≈ 2.08e17.
- The attacker wraps 2.5e17+1 and gets 2 shares.
- The victim's wrap of about 5.73e16 tTokens computes 0.5, which floors to 0.
- The attacker unwraps 2 and gets about 2.578e17.

**`sandwichFromNoSharesDeposit`: the record is wrong.**
- `property_rules` describes the run-6 witness (S = 1, vs = 1, rate = 2) as "victim deposit mints 0" and gives the root cause as F1. In the run-6 trace the victim's deposit **mints 2**:
  - before the deposit, V ≈ 0.4514·2^256 and S+vs = 3;
  - the deposit adds T ≈ 0.302·2^256 tTokens;
  - 3T/(V+1) = 2.0077, which floors to 2.
- The attacker entered with 1 share at an almost exact price. It captures part of the victim's 0.0077-share rounding remainder and gains about 0.15% of its entry.
- So the genuine entry-side sandwich is a **just-in-time capture of the victim's under-mint rounding remainder**, and the zero mint (F1) is only its extreme case. A `shares > 0` check, the remedy implied by "root cause = F1 (no shares>0 check)", would not stop it.
- The profit is bounded by the attacker's share of at most one share's value. It matters only when shares are expensive, as in the inflated or donation-raised state that F1 also needs. That is the accurate link to F1.
- The round-1 small witness quoted alongside (S = 0, V = 1, vs = 1, rate = 0.5e18, 6 back for 5) is correct and is a zero mint. But it is not the run-6 trace.

**The exit-side rules removed (point (1) of the brief).** Removing them is consistent with the skill and with round-1 change 4, which offered: get a verdict, send the rules to the resolver, or drop them. Keeping the rules as TIMEOUT would have held the unit open under Completion (b).
- The removed rules were narrower records. The property's formalization is the four strict `sandwichVictim*` rules, which are in run 6 and VIOLATED, so the property mapping is still total.
- The open part is not dropped silently. It is recorded as UNPROVEN in three places: the spec comment (lines 504–508), `property_rules` (`exit_side_with_wrap_or_deposit_front_run`) and the commentary, with the job ids of runs 4 and 5.

Two gaps in that record:
- "No resolver call available" does not say *why*. The skill requires a reason when the resolver is unavailable: missing scopes, no calls left, or none granted in the brief. `budget.md` records no resolver allocation or use.
- The 8 rules are labelled "closed as prover limitation". They have no result in the final run, so they are not expected-to-fail rules in the Completion (b) sense. They are skipped narrower records, and the case they cover is unproven. The label should say that, so that the report does not count them as rules that ran.

### F3 (overflow blocks exit): genuine, low severity. Classification is correct.

`depositorCanUnwrapMintedWrap`, run 6:
- The caller holds 10 tTokens; S = 0, V = 0, vs = 2^252.
- wrap(8) mints 8·2^252 = 2^255 shares.
- unwrap(2^255) computes 2^255·9, which overflows. The amount owed would be 8, which cannot overflow the caller's own credit.

`depositorCanUnwrapMintedDeposit`, run 6:
- S = 2^255−1, V = 0, and the rate is in (4e18, 8e18].
- deposit(8) adds 1 tToken and mints 2^255 shares. Then S' = 2^256−1.
- unwrap computes S'+vs = 2^256, and 2^255·2 = 2^256. Both overflow.

The permanent block conserves: V = 2^256−1−204. Another actor wraps its 204 tTokens and mints 0. Then V = 2^256−1, and every unwrap, even unwrap(0), reverts on V+1.

Severity is low. As the generator states, every witness needs totals near 2^256 or extreme deployer values of vs or rate.

## 7. Meaningful contract interaction
No issue. Every assertion compares contract outputs or storage:
- `unwrapValue` and `accountValue` read the contract's view functions;
- the preview rules compare the contract's view function with its own execution.

## 8. Property coverage
No blocking issue. Each property is formalized:
- `previews_match_execution`: both sides are bounded, by equality.
- `donation_cannot_zero_a_deposit`: by the causal rules plus the empty-state rules. In the empty state the victim alone always mints t·vs ≥ 1, so those rules are causal by construction.
- `holder_can_always_exit`: clause 2 rests on the written induction argument.
- `sandwich_is_unprofitable`: by the strict rules, with the exit-side zero-share case recorded as UNPROVEN.
- The rest are as accepted in round 1.

## Required changes
These are corrections to the record only. The spec, the confs and the run-6 results stay as they are, run 6 remains the completion run, and no prover job is needed.

1. **`sandwichFromNoSharesDeposit` record** (`property_rules` and commentary F2):
   - Correct the run-6 witness. The victim's deposit mints 2 (3T/(V+1) = 2.0077), not 0. The attacker's entry of 1 share at an almost exact price captures part of the 0.0077-share remainder, a gain of about 0.15%.
   - Restate the entry-side root cause as "just-in-time capture of the victim's under-mint rounding remainder, at most one share's value, large only when the share price is inflated; the zero mint (F1) is the extreme case; a `shares > 0` check alone does not prevent it".
   - Keep the round-1 small zero-mint witness, labelled as a round-1 illustration.
   - Remove "(no shares>0 check)" from the `sandwichFromNoSharesWrap` root-cause text, or qualify it the same way.
2. **Exit-side removal record:**
   - Say *why* no Timeout Resolver call was available, for example none granted in the brief, or none left in the run's 3. If the orchestrator granted none, say that.
   - Relabel `exit_side_with_wrap_or_deposit_front_run` as "8 narrower rules skipped after TIMEOUT in runs 4–5 (prover limitation); not in the final run; the exit-side zero-share sandwich with a wrap/deposit front run is UNPROVEN". Drop "closed as prover limitation", so the report does not count them as expected-to-fail rules that ran.
3. **Concrete witness for `sandwichVictimDeposit`.** Replace "see commentary" with the run-6 scenario: the front run is wrap(0) and the back run redeem(0). The victim's deposit adds 1 tToken and mints 1, and the floored value of the attacker's existing shares rises by 1.
4. **Commentary F1 and F3:**
   - Swap the holdings in the empty-state F1 witness: the victim holds 169 tTokens and the attacker 111.
   - In F3, record that the run-6 counterexamples of `othersCannotBlockUnwrap/wrap` and `othersCannotBlockRedeem/deposit` use the wrapper as an actor (u, respectively eo). That cannot happen. Record that the finding stands on the other instances and on the hand witness with ordinary accounts.
   - Optionally, in a later run, add `require u != currentContract && eo.msg.sender != currentContract` with the existing justification.
5. **Spec comment at `othersCannotBlock*` (lines 289 and 308).** The post-state `requireReachable2` re-requires conservation, which is not an invariant. Say that it holds on the post-state because a real token's mint reverts on supply overflow, and that on the paths that matter conservation is unchanged or reduced: `unwrap`, `wrap` and `transferTokens` only move tTokens, and `redeem` burns them. This is a comment-only edit.
   - The `.spec` file is the file Run 6 checked. If you change it, either re-run the full suite, or confirm with a typecheck that the edit touched comments only and say so in the record.
