# token-ledgers — commentary (round 1)

**Unit status: ACCEPTED** (judge round 1).

## Spec and partition
- Spec: `certora/specs/token-ledgers.spec`, 13 rules (6 parametric), one part: `certora/confs/token-ledgers-p1.conf`
  (base `Wrapper.conf` + overlay: `rule_sanity: basic`, `global_timeout: 1800`, `parametric_contracts: [Wrapper]`).
- Imports: `summaries/Wrapper_base_summaries.spec`, `summaries/Wrapper_call_resolution.spec` (both empty of summaries).
- No invariant file imported, no `requireInvariant`: no rule needed a structural invariant (no rule failed on an impossible start state).

## Decisions
- Ledger sums: two `mathint` ghosts (`sumTBalance`, `sumAssetBalance`) maintained by `Sstore` hooks on `tBalance` / `assetBalance`.
  Only differences within one rule are asserted, so the ghosts' initial values are irrelevant (no `init_state` axiom needed).
  Not persistent; nothing havocs them (the Wrapper makes no external calls).
- Bounds with division ("at most a*1e18/rate", "at most removed*rate/1e18") are stated multiplicatively
  (`added*rate <= a*1e18`, `paid*1e18 <= removed*rate`), which for integer `added`/`paid` is exactly `<= floor(...)`; no tolerance added.
- Combined asset value (property market_conversion_never_favors_caller clause 3) scaled by 1e18:
  `sumAsset*1e18 + sumT*rate`; asserted non-increasing over deposit and redeem (filter restricts the parametric rule to those two
  methods, which is exactly the scope of that clause).
- `transfer_cannot_be_blocked`: the excluded revert is computed before the call as
  `to != msg.sender && tBalance[to] + t > max_uint256` (a self-transfer cannot overflow since the credit restores the debited value).
  Premises `tBalance[msg.sender] >= t` and `msg.value == 0` are the property's own. No other requires; "every reachable state" is
  covered by starting from an arbitrary state (a superset of reachable states).

## Assumptions (each justified in the spec)
- `wrapperTBalanceDecreasesOnlyWithShareBurn`: `require e.msg.sender != currentContract` — src/Wrapper.sol contains no external
  call of any kind, so the Wrapper can never be msg.sender of its own entry points. Without it, `transferTokens` "called by the
  Wrapper" would trivially debit the Wrapper's tBalance — an unreachable scenario.
- `transferMovesExactly`: `to != msg.sender` (property premise), `u` is a third party for the tBalance check (property premise
  "no other tBalance"); assetBalance/balanceOf are checked for an arbitrary `v` (all addresses, including sender/recipient).
- `onlyOwnerCanDebitTTokens`: `u != currentContract` is the property's quantifier.

## Model ledger
- No external contracts: Wrapper has no external calls; the market is internal arithmetic at the immutable `rate`.
  `DummyERC20Impl` is in the scene but `parametric_contracts` restricts `method f` to Wrapper (the properties are about Wrapper's methods).

## Results (run 1, full run, 1 part)
- https://prover.certora.com/output/4881420/c47cd88c0eb94126a3d9050944c81b14 — all 13 rules VERIFIED, `rule_sanity: basic` passed.
- No findings, no expected-to-fail rules, no skipped properties.

## Budget
- 1 prover job, ~1 minute (allowance: 9 jobs / 100 min).
