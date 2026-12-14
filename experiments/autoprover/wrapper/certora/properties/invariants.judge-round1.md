VERDICT: ACCEPT

# invariants — judge round 1

Reviewed: `certora/specs/invariants.spec` (4 invariants, 1 parametric rule, 1 exported CVL function),
`certora/confs/invariants-p1.conf`, `src/Wrapper.sol`, `invariants.property-suite.json` (3 properties, the authority),
`invariants.property_rules.json`, `invariants.commentary.md`, `certora/analysis/application.json` (Deployer assumption
rate > 0, virtualShares >= 1), saved report `certora/logs/invariants-p1_run2.report.json`
(job cb95a1f0ea544eec969e143bf490efab: 185 nodes VERIFIED, 0 violated/timeout/error; every `rule_not_vacuous` and
`invariant_not_trivial_postcondition` sanity node VERIFIED). The spec file was last written (13:14:09) before that
run was submitted (13:14:15), so the run is of the reviewed text. `validate-properties` on the suite: no error, no
warning; tags match `property_rules`. Docs consulted: cvl/invariants.html, cvl/ghosts.html, cvl/expr.html.

## 1. Code smells
No issue. All four methods-block entries are `envfree` and used. No type-bound requires, no require that only
prevents a revert. `to_mathint(totalSupply())` is redundant (G19) but harmless. The assert in
`deploymentParametersSane` (`rate() == rateBefore && virtualShares() == virtualSharesBefore`) is true for every
method because both are Solidity `immutable`s; that is not a CVL tautology but a fact the compiler guarantees, and
it is exactly the induction step the property asks for (see criterion 8). Noted, not a finding.

## 2. Guideline compliance
No issue. Every rule ends in an assert (G1); contract results in `uint256`, comparisons in mathint (G3/G4/G19);
`method f` is a rule parameter (G12); `requireDeploymentParametersSane()` ends in `return` and has no returns
clause (G14/G15); no `persistent` ghost (G20); the ghost mirror is needed because CVL sums only ghost mappings
(expr.html, "Ghost Mapping Sums"), so G23 is respected; invariant parameters instead of `forall` (G22);
"every method" properties are parametric (G25). No preserved block `require`s the invariant itself (G18).
`currentContract.rate` / `.virtualShares` in the CVL function is direct immutable access, documented in
expr.html ("Direct immutable access").

## 3. Precondition validity
No issue. `shareBalanceMirror` is inductive on its own (hook), `totalSupplyEqualsSumOfBalances` needs only the
mirror at `e.msg.sender`, `balanceAtMostTotalSupply` needs the two above; the dependency chain is acyclic and every
`requireInvariant`ed invariant is VERIFIED in this run. All invariants hold at the constructor (base step VERIFIED).

## 4. Overconstrained inputs
No issue after scrutiny of each bare require.
- `init_state axiom forall a. balanceGhost[a] == 0` and `init_state axiom (usum a. balanceGhost[a]) == 0`: sound.
  invariants.html defines the initial state as newly created storage with every variable 0; ghosts.html states
  init_state axioms are added only before the base-step check and are never used in rules or preservation steps.
  The pointwise axiom mirrors the all-zero `balanceOf`; the usum axiom is its logical consequence (sum of all-zero
  entries), so it adds no assumption beyond the first and cannot be inconsistent with it; the base-step
  `rule_not_vacuous` nodes are VERIFIED. The constructor writes no `balanceOf`, and any write would go through the
  hook anyway.
- `wrapperHoldsNoOwnShares` preserved `require e.msg.sender != currentContract`: the criterion-4 carve-out
  (C outside the verification task) does not literally apply, since C is Wrapper itself, so it was checked against
  the general bar instead. The evidence is outside the spec and verifiable: `src/Wrapper.sol` contains no external
  call of any kind (no `.call`, `delegatecall`, `staticcall`, `this.`, interface call or `new`; the preview calls
  are internal jumps), so Wrapper never executes a CALL and can never be its own `msg.sender`; and its CREATE
  address has no private key, so neither an EOA nor an EIP-7702 delegation can sign as it. The excluded state is
  unreachable, not merely unrealistic. Accepted.
- `deploymentParametersSane` premise `rateBefore > 0 && virtualSharesBefore >= 1`: this is the property's own
  premise ("Under the deployer's stated assumption ...") and the Deployer assumption of application.json, not a
  narrowing.

## 5. Trivializing or unfaithful models
No issue. Wrapper makes no external calls; both summary files are empty; `DummyERC20Impl` is in the scene but
unreferenced by Wrapper and excluded by `parametric_contracts: [Wrapper]`. The only model is the ghost mirror, and
its agreement with storage is itself proven (`shareBalanceMirror`). The Sstore hook covers every write to
`balanceOf`: I listed the sites from the source myself, `wrap` (L61 +=), `unwrap` (L68 -=), `deposit` (L85 +=),
`redeem` (L92 -=); the constructor writes none; there is no `delete`, no assembly, no other writer.

## 6. Manifest errors
No issue. All rules VERIFIED; no expected failures claimed.

## 7. Meaningful contract interaction
No issue. Every assertion reads contract state (`totalSupply()`, `balanceOf()`, `rate()`, `virtualShares()`)
or the hook-written ghost whose agreement with storage is proven. `deploymentParametersSane` would fail on a
contract where any method wrote either parameter.

## 8. Property coverage
No issue.
- `total_supply_equals_sum_of_balances`: clause 1 by `totalSupplyEqualsSumOfBalances` (together with the proven
  `shareBalanceMirror`, this is totalSupply == sum of `balanceOf`); clause 2 by `balanceAtMostTotalSupply(a)`.
- `deployment_parameters_sane`: the inexpressibility claim is confirmed by the docs: invariants.html, "the
  arguments of the constructor are not captured in the preserved block", and "Invariants are the only mechanism in
  CVL for specifying properties of constructors". An invariant therefore cannot carry the property's premise into
  its base step (run 1 showed the base step violated exactly at `_rate = 0` / `_virtualShares = 0`, the inputs the
  premise excludes). The rule proves the induction step over all 17 Wrapper methods; the base step is
  `virtualShares = _virtualShares; rate = _rate;` (src/Wrapper.sol:28-31), a one-line, assignment-only fact that
  turns the premise into the state predicate. This is the same claim as the property, not a narrower one; only
  the base step is by inspection. A harness whose constructor `require`s the premise would machine-check the base
  step, but it would replace the verified contract for every unit and buy nothing for an immutable that is
  assigned once; I do not require it. Clause 2 ("so no preview or conversion divides by zero") is a direct
  corollary, and I checked the denominators in the source: `rate` (> 0), `totalSupply + virtualShares` (>= 1;
  overflow is a checked-add panic, not a division by zero), `totalVaultShares() + 1` (likewise), `SCALE` (constant).
  `requireDeploymentParametersSane()` is honest: it assumes exactly the deployer premise on the immutables (which
  equal the constructor arguments), its reason string names both the backing rule and the premise, and it is the
  correct export, since a rule cannot be `requireInvariant`ed.
- `wrapper_holds_no_own_shares`: `wrapperHoldsNoOwnShares`, with the require accepted under criterion 4.

## Required changes
None for this unit.

## Note for the orchestrator (other unit, not a condition of this verdict)
`certora/specs/share-accounting.spec` (in progress) still writes `requireInvariant deploymentParametersSane();` at
lines 74, 89, 170, 185, 202, 212 and 226. `deploymentParametersSane` is a rule, not an invariant, so those lines
will not typecheck. They must call the exported `requireDeploymentParametersSane()` instead. That spec also
`requireInvariant`s `allSharesAreBackedNoOverflow`, which is not in invariants.spec; its owner must be identified
and the invariant proven before share-accounting can close (completion gate (d)).
