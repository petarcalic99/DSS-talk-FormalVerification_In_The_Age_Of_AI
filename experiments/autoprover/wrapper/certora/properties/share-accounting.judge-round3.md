VERDICT: ACCEPT

# share-accounting — judge, round 3

## What I reviewed

- The spec `certora/specs/share-accounting.spec`, last modified 14:51:11.
- The confs `-p1` and `-p2`, last modified 14:51:25.
- `src/Wrapper.sol`.
- The property suite, `property_rules.json` and the commentary.
- The verdicts of judge rounds 1 and 2.
- `invariants.spec`. Its md5 is 84de6bbbc3d9b1cff542e2e3115ed2ae, the same as recorded at the final run. It was last modified at 13:14, and the invariants unit is ACCEPTED.

I read the run-7 verdicts and counterexamples with `prover-cli --verdicts`:
- p1: 8365d7214c0b4d5993fe612fb5fc870e
- p2: 7e7b06d4a4e5425d9c9dde985e569b86

## Completion gate

**(b) Run 7 is a clean full run of the final spec text.**
- Timing: the run-7 logs were written at 14:51:31 (p1) and 14:51:36 (p2). The spec and the confs are both older than that. The spec was not modified after the run was submitted.
- Coverage: the two parts' `rule` lists together cover all 36 rules and invariants in the spec. Both jobs SUCCEEDED, with `rule_sanity: basic`.
- Results: 21 VERIFIED and 15 VIOLATED. Nothing ended TIMEOUT, ERROR or SANITY_FAILED, and every rule has a result.
- Every VIOLATED rule is marked expected-to-fail in `property_rules`, and each one shows its violation in run 7:
  - `depositorCanUnwrapMinted{Wrap,Deposit}`;
  - `holderCanAlways{Unwrap,Redeem}`;
  - `othersCannotBlockUnwrap`, violated by transferTokens, wrap and deposit (3 of 17 methods);
  - `othersCannotBlockRedeem`, violated by transferTokens, wrap, unwrap, redeem and deposit (5 of 17);
  - the 4 `sandwichVictim*` rules;
  - `sandwichFromNoShares{Wrap,Deposit}`;
  - the 4 `donationCannotZero*` rules.
- The per-rule statuses are the same as in run 6.

**(c) The mapping is total and validates.**
- Every property in the suite is mapped in `property_rules`.
- The 8 exit-side narrower rules are recorded as skipped with a reason, and the case they cover is recorded as UNPROVEN.
- `validate-properties . certora/properties/share-accounting.property-suite.json` exits 0 with no error and no warning. The tagged rules per property match `property_rules`.

**(d) Invariants.** Every invariant the rules `requireInvariant` is VERIFIED in the accepted invariants unit:
- `totalSupplyEqualsSumOfBalances`;
- `shareBalanceMirror`;
- `balanceAtMostTotalSupply`;
- `wrapperHoldsNoOwnShares`;
- the `deploymentParametersSane` premise.

The invariant file is unchanged since that unit's clean run, and run 7 used that same version.

**(e)** Not applicable: the spec does not import any difficulty summaries.

## Round-2 required changes: status

| # | Item | Status |
|---|---|---|
| 1 | `sandwichFromNoSharesDeposit` record | **Done.** The run-6 witness now reads "mints floor(2.0077) = 2". The root cause is now JIT capture of the victim's under-mint rounding remainder, with the zero mint as the extreme case, and it says a `shares > 0` check alone would not prevent it. The round-1 zero-mint witness is kept and labelled as an illustration. The `sandwichFromNoSharesWrap` root-cause text is qualified the same way. |
| 2 | Exit-side removal record | **Done.** The rules are relabelled "SKIPPED narrower rules (not expected-to-fail; not in the final run)", and the case is UNPROVEN. The reason no resolver call was used is now stated: the orchestrator allotted none, to stay within budget. "Closed as prover limitation" is gone from `property_rules`. |
| 3 | `sandwichVictimDeposit` witness | **Done.** The run-6 wrap(0)/redeem(0) witness is now concrete, and a run-7 instance has been added (see the observation under criterion 6). |
| 4 | Commentary F1 and F3 | **Done.** In the empty-state F1 witness, the victim now holds 169 and the attacker 111. F3 records that the run-6 instances used the wrapper as an actor. The optional `require u != currentContract && eo.msg.sender != currentContract` was added to both `othersCannotBlock*` rules and run again in run 7. |
| 5 | Comment on post-state conservation | **Done.** Spec lines 291–296 and 317–322 say that conservation is not inductive (deposit mints into the wrapper), that it is re-required as the funded-ledger assumption because a real token's mint reverts on supply overflow, and that the other paths move or burn tTokens. |

## 1. Code smells
No issue. Since round 2 the only code change is the new `require` in `othersCannotBlock*`. It is a real premise about the caller, it does not just prevent a revert, and it is not tautological. The blank lines where removed rules used to be are cosmetic.

## 2. Guideline compliance
No issue.
- In `othersCannotBlock*`, `lastReverted` is still read immediately after each `@withrevert` call.
- `owed` and `ownCreditOverflow` are computed before the call.
- The `storage init` / `at init` pattern is unchanged from what round 2 accepted.

## 3. Precondition validity
No issue.
- Every run-7 counterexample I inspected starts from a state that satisfies `requireReachable2`, meaning the proven invariants plus conservation.
- The wrapper-as-actor states flagged in round 2 are now excluded. In run 7, `othersCannotBlockUnwrap/wrap` has u = 0xa180 holding 5 shares, with V = 0 and S ≈ 0x1f07…b2. The other actor, 0xc100 with 225 tTokens, calls wrap(165), which mints about 0xfffc…, so S becomes 0xfffe…4f and S+vs overflows in u's unwrap(5).
- `othersCannotBlockRedeem/deposit`: u = 0xa180 holds 2^251 shares and S = 0x17ff…ff. 0xc100's deposit adds 1 tToken and mints 0x9000…01, so S becomes 0xa800…00. Both actors are ordinary accounts.

## 4. Overconstrained inputs
No issue. The new `require u != currentContract && eo.msg.sender != currentContract` is justified because Wrapper makes no external calls. I checked this in `src/Wrapper.sol`: it has no `call`, `delegatecall`, `staticcall` or interface call, so the wrapper can never be `msg.sender` of a call into itself. This is the same justification used in `sharePriceNeverDecreases`, `previewUnwrapMatches`, the sandwich rules and `invariants.spec`, all accepted earlier. It excludes only states that cannot occur, and none that the property is about.

Every other `require` is unchanged from round 2 and was accepted there.

## 5. Trivializing or unfaithful models
No issue. There are no summaries and no external contracts, so the model ledger is correctly empty. The funded-ledger and conservation assumption is labelled as a modelling assumption wherever it appears, as round 2 confirmed.

## 6. Manifest errors / expected-fail classification
No blocking issue.
- F1, F2 and F3 keep the classifications that round 2 verified.
- The run-7 F3 instances are re-witnessed with ordinary accounts, as described under criterion 3.

One non-blocking observation on the new run-7 `sandwichVictimDeposit` witness:
- The attacker holds 6/7 of the supply at V = 2^256−9, with vs = 1. It donates 5, which makes V = 2^256−4. The victim's deposit adds 2 tTokens and mints 0.
- The victim would mint 0 even without the donation: 2·(S+vs)/(V+1) ≈ 2·0.4375 ≈ 0.875, which floors to 0.
- So the donation is not causal. The gain is the victim's 2 tTokens accruing to the attacker's 6/7 share, while the attacker recovers about 6/7 of its own donation.
- This agrees with the "passive accrual" classification. The commentary's wording ("donates 5 tTokens. The victim's deposit then mints 0") could be read as causal, and the report should not present it that way.
- This is a reporting note, not a required change.

## 7. Meaningful contract interaction
No issue. Every assertion still compares contract outputs or storage reads.

## 8. Property coverage
No issue. All 9 properties are formalized, with their clauses mapped to rules.
- `sandwich_is_unprofitable` rests on the four strict `sandwichVictim*` rules. The exit-side zero-share case with a wrap or deposit front run is explicitly UNPROVEN. That covers only narrower records, and the strict rules remain in the final run.
- No tolerance lacks a source. `depositor_loss_bounded_by_rounding` takes its bound from the property text.
- The overflow-excluding `holder*RevertsOnlyOnOverflow` rules are labelled as narrower and are not counted as formalizing the property.

## Required changes
None. Run 7 is the completion run for this unit.

For the orchestrator, record-keeping only:
- Set the status in `property_rules.json` and the commentary to ACCEPTED. It currently reads "generated (awaiting judge)".
- When writing the report, present the run-7 `sandwichVictimDeposit` instance as passive accrual and not as a donation-caused zero mint (criterion 6).
