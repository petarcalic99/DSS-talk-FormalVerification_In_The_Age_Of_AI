# invariants unit — commentary (round 1)

**Unit status: ACCEPTED** (judge round 1).

Spec: `certora/specs/invariants.spec`. One part, `certora/confs/invariants-p1.conf` (4 invariants + 1 parametric rule, all parametric, <= 8).

## Runs
- run 1 (iter 1): https://prover.certora.com/output/4881420/17fd4eabbc7e4c92a6a9ce6d0a871f4a — mirror, balance<=supply, no-own-shares VERIFIED; two base-step VIOLATIONs:
  - `totalSupplyEqualsSumOfBalances` base step: usum of the ghost was 1 although `init_state axiom forall a. balanceGhost[a] == 0` held — the prover does not derive the sum from the pointwise axiom. Fix: also state `init_state axiom (usum address a. balanceGhost[a]) == 0` (a consequence of the pointwise axiom; a fresh contract has all-zero storage and the constructor writes no balance).
  - `deploymentParametersSane` (then an invariant) base step: constructor called with arbitrary arguments, rate = 0. A `preserved constructor()` require on `currentContract.rate` is overwritten by the constructor's store, and invariants.html states the constructor's arguments are not in scope of `preserved constructor()`. The counterexample is exactly the deployer input the property's premise excludes, so it is not a finding.
- run 2 (iter 2, final full run): https://prover.certora.com/output/4881420/cb95a1f0ea544eec969e143bf490efab — every rule/invariant VERIFIED, rule_sanity basic, no sanity failures.

## Decisions
- **Sum of balances.** CVL sums only ghost mappings, so `balanceGhost` mirrors `balanceOf` via an Sstore hook (no Sload `require`). Its agreement with storage is proven as the helper invariant `shareBalanceMirror(a)` (untagged), and `totalSupplyEqualsSumOfBalances` `requireInvariant`s it for `e.msg.sender` (the only balance key any method writes). `usum` gives "sum >= every entry", which with the two proven invariants yields clause 2, `balanceAtMostTotalSupply(a)`.
- **Deployment parameters.** Formalized as the parametric rule `deploymentParametersSane`: from a state where rate > 0 and virtualShares >= 1 (the deployer premise), every method leaves both values unchanged (strict equality, which implies the sane bounds). Base step is by the constructor's code (`virtualShares = _virtualShares; rate = _rate;`) plus the premise; the prover cannot express it (see run 1). Components cannot `requireInvariant` a rule, so the file exports `requireDeploymentParametersSane()`, a documented `require` backed by this rule ("justification rule" pattern of prover-loop.md). A cleaner alternative, needing a shared-file change at the barrier: a harness `WrapperHarness is Wrapper` whose constructor does `require(_rate > 0 && _virtualShares >= 1)`, verified instead of Wrapper; then this could be a real invariant.
- **Wrapper holds no own shares.** Shares are only credited to `msg.sender`. Preserved block: `require e.msg.sender != currentContract`, justified by src/Wrapper.sol containing no external call of any kind, so Wrapper can never be its own caller. This is a fact verifiable from the source, not a realism argument.

## Assumptions (trust)
1. Deployer premise `_rate > 0`, `_virtualShares >= 1` (application.json) — rule premise and `requireDeploymentParametersSane()`.
2. `msg.sender != address(this)` in `wrapperHoldsNoOwnShares` preservation — justified above.
3. `init_state` axioms for the ghost (all zero, sum zero) — fresh storage is zero and the constructor writes no balance.

## Model ledger
No external contracts: Wrapper makes no external calls; the scene's DummyERC20Impl is excluded by `parametric_contracts: [Wrapper]` and is not used by any rule. Summary files imported are empty.

## Expected failures
None.
