# share-accounting: commentary (round 3, generator)

**Unit status: ACCEPTED** (judge round 3, on final full run 7; rounds 1 and 2 were REJECT). Judge note for the report: the run-7 `sandwichVictimDeposit` instance is passive accrual (the victim's deposit mints 0 even without the donation), not a donation-caused zero mint.

Spec: `certora/specs/share-accounting.spec` (36 rules/invariants). The final full run is run 7 (round 3):
- p1: https://prover.certora.com/output/4881420/8365d7214c0b4d5993fe612fb5fc870e
- p2: https://prover.certora.com/output/4881420/7e7b06d4a4e5425d9c9dde985e569b86

Run 7 has the same per-rule statuses as run 6. The round-3 spec edits touch only `othersCannotBlock*`:
- a comment explaining why tToken conservation is re-required on the post-state;
- `require u != wrapper && eo != wrapper`, with the existing justification that Wrapper makes no external calls.

Every other rule is textually unchanged, so the run-6 witnesses quoted below still witness the same rules.

Notation: S = totalSupply, V = tBalance[address(this)], vs = virtualShares, price = (V+1)/(S+vs).

## Modelling decision: funded ledgers
Wrapper has no function that credits tBalance or assetBalance from nothing. On the contract as deployed, every ledger therefore stays zero forever, and every property holds trivially.

Following the contract's NatSpec, the ledgers are treated as stand-ins for real tokens. Rules start from arbitrary funded ledgers, constrained by two things:
- the proven structural invariants;
- tToken conservation (`requireTTokenConservation`). The tTokens of the accounts a rule involves, plus the wrapper's, sum to at most 2^256−1. This is a modelling assumption, not a proven invariant. Accounts that a counterexample never reads can be taken as holding zero.

So every witness below respects conservation of the whole ledger. VERIFIED rules over-approximate the start states. Every finding is reachable only under this model. The decision is also recorded at the top of the spec and on every finding in `property_rules.json`.

## Partition
- p1: 20 rules, 5 parametric.
- p2: 16 rules, the slow part: previews, sandwiches, donation.

## Changes in round 2 (judge round 1)
1. **Previews.** The four rules now assert equality for the return value and for the balance change: `preview*Matches`. All four are VERIFIED, so both sides are bounded.
2. **Donation.** The causal rules `donationCannotZero{Wrap,Deposit}` replace round 1's unconditional rules. Each rule:
   - snapshots `init`;
   - checks that the victim's call alone, `at init`, adds t > 0 and mints more than 0;
   - from `init`, runs the attack (wrap and/or donation, in either order), then the victim's call;
   - asserts that the victim's call still mints more than 0.

   The empty-state rules are kept.
3. **depositor\*.** All four rules now `requireReachable(e.msg.sender)`. The non-revert rules are still VIOLATED, and only by overflow. The new witnesses come from valid start states (see F3).
4. **Sandwich.** Findings reclassified (see F2). The exit-side rules for an attacker who starts with no shares were split by front run and back run:
   - With a donation as the front run, all four are VERIFIED.
   - With a wrap or deposit as the front run, all 8 timed out in run 4 (job 37490660, which also hit the global timeout) and again in run 5 (job 48d75ee6, with `-splitParallel`). They were removed as a prover limitation, and that case is UNPROVEN. No resolver call was available.
5. **Conservation.** `requireTTokenConservation` was added to `requireReachable` and `requireReachable2`, with a justification at the code.
6. **Induction argument** for `othersCannotBlock*`: see below.

## Induction argument (holder_can_always_exit, clause 2)
Take any sequence c1..cn of calls by other actors, starting from a reachable state R0 in which u's exit succeeds. Every Ri is reachable, because the invariants we require are proven inductive, so each one holds in every Ri.

Suppose some call ck made u's exit revert, and let ck be the first such call. Then the exit succeeds in R(k−1) and reverts in Rk. That pair is exactly what `othersCannotBlock*` checks: an arbitrary reachable pre-state, an arbitrary method with arbitrary arguments from another actor, and the exit before and after.

So the single-call rule VERIFIED for every method would imply the claim for every sequence. Conversely, any violation of the single-call rule is already a sequence of length 1. The premise balanceOf[u] ≥ s carries through, because other actors cannot change u's shares (`shareOperationsOnlyAffectCaller`, VERIFIED, plus transferTokens does not touch balanceOf).

## Findings (expected-to-fail)
### F1: zero-share mint caused by a donation or wrap
Covers `donationCannotZero*`. The root cause: wrap and deposit have no `shares > 0` check, and V can be inflated from outside the wrapper. The attacker needs no role. The victim loses the tTokens it adds.
- **Empty state, conserving** (runs 6 and 7). The victim holds 169 tTokens and the attacker 111. The attacker donates 12, then wraps 4 and gets 0 shares, so V = 16. The victim's wrap(8) mints floor(8·vs/17) = 0 for vs ≤ 2. Without the attack it mints 8·vs.
- **Causal deposit** (run 4, job b4acce16). Start with V = 1. The victim's deposit(5) alone adds 2 tTokens and mints 2. Instead, the attacker (13 tTokens) wraps 7 and gets 7 shares, then donates 12, so V = 20. The same deposit then adds 2 tTokens and mints 0.

### F2: sandwich_is_unprofitable, strict wording
**Genuine entry-side sandwich: just-in-time capture of the victim's under-mint rounding remainder.** Covers `sandwichFromNoShares{Wrap,Deposit}`, where the attacker starts with no shares. The gain is at most about one share's value, and it is large only when the share price is inflated, for example by a donation. F1's zero mint is the extreme case. A `shares > 0` check alone would not prevent it.
- `sandwichFromNoSharesDeposit`, run 6: the attacker enters with 1 share at an almost exact price.
  - Before the victim, S+vs = 3 and V ≈ 0.4514·2^256.
  - The victim's deposit adds T ≈ 0.302·2^256 tTokens and mints floor(3T/(V+1)) = floor(2.0077) = 2 shares.
  - The attacker's exit captures part of the 0.0077-share remainder, a gain of about 0.15%.
- Round-1 illustration of the zero-mint extreme case: S = 0, V = 1, vs = 1, rate = 0.5e18.
  - The attacker wraps 5 and gets 2 shares.
  - The victim's deposit(1) adds 2 tTokens and mints 0.
  - The attacker gets 6 back for 5 paid.
- `sandwichFromNoSharesWrap`, run 6, also a zero mint: S = 0, vs = 2, V ≈ 2.08e17.
  - The attacker wraps 2.5e17+1 and gets 2 shares.
  - The victim's wrap of about 5.73e16 computes 0.5 and mints 0.

**`sandwichVictim{Wrap,Deposit,Unwrap,Redeem}` are not sandwich exploits.** In every witness:
- the front run is a no-op (wrap(0)) or a loss (deposit that mints 0);
- the "profit" is the victim's rounding loss accruing to shares the attacker already held.

That accrual is exactly what `share_price_never_decreases` requires ("rounding always favors the remaining holders"). `depositorLossBounded*` bounds the victim's loss at about one share's value. The two properties pull against each other, and these rules record that the strict wording is violated by passive accrual.

**How it happens on the exit side.** It is the tToken floor in `previewUnwrap`, not the asset floor in redeem.
- VictimRedeem (run 6): S = 17, V = 4, vs = 1. The attacker holds 7 shares, and its front run is wrap(0). The victim's redeem(5) gets tt = floor(5·5/18) = 1. The floored remainder stays in V and raises the floored value of the attacker's shares.
- VictimDeposit, run 6: the front run is wrap(0) and the back run redeem(0), both no-ops. The victim's deposit adds 1 tToken and mints 1. The floored value of the attacker's existing shares rises by 1.
- VictimDeposit, run 7: the attacker holds about 86% of the supply at V = 2^256−9 and donates 5 tTokens. The victim's deposit then mints 0, and the remainder again accrues to the shares the attacker already held.
- VictimUnwrap: same mechanism. S = 6, V = 4. The attacker's front run deposit(2) mints 0, which is a loss. The victim's unwrap(2) gets floor(2·5/7) = 1.

**Exit side, attacker starting with no shares:**
- VERIFIED when the front run is a donation.
- UNPROVEN when the front run is a wrap or deposit: the 8 narrower rules were skipped (see Prover limitations).

### F3: exit blocked by overflow in intermediate arithmetic
Covers `holderCanAlways*`, `othersCannotBlock*` and `depositorCanUnwrapMinted*`. The arithmetic uses no mulDiv, and the overflowing terms are V+1, s·(V+1), S+vs and tt·rate. `holder*RevertsOnlyOnOverflow` are VERIFIED, so overflow is the only revert cause besides the caller's own credit overflowing.

Conserving witnesses (run 6):
- **Permanent block.** S = 0, vs = 1, V = 2^256−1−204. Another actor holds the remaining 204 tTokens and wraps all of them, minting 0, which makes V = 2^256−1. From then on every unwrap, even unwrap(0), reverts on V+1, and nothing can lower V. The same works through a donation or a deposit.
- **Depositor.** The caller holds 10 tTokens, and S = 0, V = 0, vs = 2^252. wrap(8) mints 2^255 shares. unwrap(2^255) reverts because 2^255·9 ≥ 2^256.

In run 6, two per-method counterexamples used the wrapper itself as an actor, which cannot happen:
- `othersCannotBlockUnwrap/wrap`, with u = wrapper;
- `othersCannotBlockRedeem/deposit`, with eo = wrapper.

Round 3 excludes both cases. The run-7 instances use ordinary accounts. For example, in `othersCannotBlockUnwrap/wrap` u = 0xa180 holds 5 shares. Another actor wraps 165 tTokens, which pushes S+vs past 2^256, and u's unwrap(5) then reverts. F3 rests on these instances and on the hand witness above.

Severity is low. Every witness needs totals near 2^256, products of at least 2^256, or extreme deployer parameters. The caller in every step is an ordinary account with no role.

## Prover limitations (skipped narrower rules)
`sandwichFromNoShares{Unwrap,Redeem}_{Wrap,Deposit}_{Unwrap,Redeem}` are 8 narrower rules.
- They timed out in run 4 (job 37490660) and again in run 5 (job 48d75ee6, with `-splitParallel`).
- They are **skipped**: removed from the spec and absent from the final run. They are not expected-to-fail rules.
- The exit-side zero-share sandwich with a wrap or deposit front run is UNPROVEN.

No Timeout Resolver call was used. The orchestrator allotted none in this run, to keep cloud cost within the prover budget that the user's free tier covers. The key's Runs API scopes were not checked.

## Conservation on the post-state (othersCannotBlock*)
The proven invariants are inductive, so they hold again after the other actor's call. tToken conservation is not inductive in this model, because deposit mints into tBalance[this]. It is re-required as the funded-ledger modelling assumption, since a real token's mint reverts on supply overflow. On every other path conservation is unchanged or reduced: unwrap, wrap and transferTokens only move tTokens between accounts, and redeem burns them.

## Model ledger
Empty: there are no external contracts and no summaries.

## Run log
| Run | Kind | Jobs | Result |
|---|---|---|---|
| 1 | full | 2 | |
| 2 | filtered | 1 | |
| 3 | full | 2 | end of round 1 |
| 4 | full | 3 | round 2 |
| 5 | retry | 1 | exit-sandwich splits |
| 6 | full | 2 | end of round 2 |
| 7 | final full | 2 | round 3 |

Round 2 used 6 jobs and 46 minutes, against an allowance of 15 jobs and 150 minutes. Round 3 used 2 jobs (run 7).
