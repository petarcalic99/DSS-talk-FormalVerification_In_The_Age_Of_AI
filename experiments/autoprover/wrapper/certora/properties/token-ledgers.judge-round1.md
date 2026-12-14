VERDICT: ACCEPT

# token-ledgers — judge round 1

Reviewed: `certora/specs/token-ledgers.spec` (13 rules), `certora/confs/token-ledgers-p1.conf`, `src/Wrapper.sol`,
`token-ledgers.property-suite.json` (7 properties, the authority), `token-ledgers.property_rules.json`,
`token-ledgers.commentary.md`, saved report `certora/logs/token-ledgers-p1_run1.report.json`
(job c47cd88c0eb94126a3d9050944c81b14: 343 nodes VERIFIED, 0 violated/timeout/error; every `rule_not_vacuous`
sanity node VERIFIED; each parametric rule instantiated on all 17 Wrapper methods, i.e. every external/public
function of `Wrapper.sol` including the getters). Relied-on invariants: none.

## 1. Code smells
No issue. Every methods-block entry is `envfree` and used (`tBalance`, `assetBalance`, `balanceOf`, `totalSupply`,
`rate`). No type-bound requires; no require exists only to stop a non-`@withrevert` revert. No tautological assert:
every assert compares post-state read from the contract with pre-state read from the contract (or with the call
argument), e.g. `added * rate() <= a * ONE_E18()` checks the implementation's mint against an independent bound.

## 2. Guideline compliance
No issue. Every rule ends in an assert (G1); contract-call results held in `uint256` or `mathint`, arithmetic in
`mathint` (G3/G4/G19); `method f` declared as a rule parameter (G12); `ONE_E18` named via `definition` (G21);
single-function properties call that function, "every external method" properties are parametric (G25).
Ghost+hook use (G23) is justified: the properties talk about sums over a mapping, which cannot be read directly.
`transferCannotBeBlocked` is a one-direction revert rule (`lastReverted => toOverflows`); that is exactly the
property's claim (a non-revert guarantee under premises), and its two requires are the property's own premises,
not truncations of a `<=>` characterisation. The conf restricts `parametric_contracts` to `Wrapper`;
`DummyERC20Impl` is an unused autosetup mock that Wrapper never references, and every property quantifies over
Wrapper's methods only.

## 3. Precondition validity
No issue. All rules start from an arbitrary (superset-of-reachable) state and verify, so no structural invariant is
needed and none can be missing. For the liveness rule `transferCannotBeBlocked`, an arbitrary start state is the
stronger form of "in every reachable state". The immutable `rate` is unconstrained (including 0); no rule needs it
non-zero (deposit reverts on 0, redeem bounds still hold).

## 4. Overconstrained inputs
No issue. Each bare require checked against the property text:
- `transferMovesExactly`: `to != e.msg.sender` is the property's premise; `u != sender && u != to` is the
  property's "no other tBalance"; asset/share balances are checked for an arbitrary `v` (sender and recipient
  included), totalSupply unconditionally.
- `onlyOwnerCanDebitTTokens`: `u != currentContract` is the property's own quantifier ("every address u != address(this)").
- `wrapperTBalanceDecreasesOnlyWithShareBurn`: `require e.msg.sender != currentContract`. Verified against the
  source, not taken on faith: `src/Wrapper.sol` contains no external call of any kind (no `call`, no interface
  call, no assembly), and a CREATE-deployed contract address has no key, so it cannot originate a transaction;
  hence Wrapper can never be `msg.sender` of its own entry points. The reason string states this. Accepted.
- `transferCannotBeBlocked`: `tBalance(sender) >= t` and `msg.value == 0` are the property's premises verbatim;
  the only excluded revert is the property's overflow exception, computed in the pre-state and correctly exempting
  the self-transfer case (debit then credit of the same slot cannot overflow).

## 5. Trivializing or unfaithful models
No issue. There are no external contracts: Wrapper makes no external calls, the imported summary files are empty,
and the report shows no resolved or unresolved calls. The "market" is in-contract arithmetic at the immutable
`rate`, verified against its real code. The sum ghosts are mathint, non-persistent, updated by `Sstore` hooks on
`tBalance` and `assetBalance`; these hooks see every write (all writes in `Wrapper.sol` are plain mapping
`+=`/`-=` stores: wrap 59-60, unwrap 70-71, transferTokens 76-77, deposit 83-84, redeem 94/96). The ghosts'
initial values are unconstrained and only used through pre/post differences; in
`marketNeverIncreasesCombinedValue` the value expression is linear in the sums, so the unknown initial values
cancel. Nothing can havoc the ghosts (no external calls).

## 6. Manifest errors
No issue. All rules state obviously-correct behaviour and all verified; no expected-to-fail rules.

## 7. Meaningful contract interaction
No issue. Every verdict depends on contract state (balances, sums of hooked stores, `rate()`) before and after a
real call. Mutation sanity: a transfer that skips the debit or credits a third party fails
`transferConservesTTokenSum`/`transferMovesExactly`; a self-transfer implemented with cached balances fails
`selfTransferKeepsCallerBalance`; debiting `from != msg.sender` fails `onlyOwnerCanDebitTTokens`; rounding up in
deposit or redeem fails `depositRoundsAgainstCaller`/`redeemRoundsAgainstCaller`/`marketNeverIncreasesCombinedValue`;
any added `require` in `transferTokens` fails `transferCannotBeBlocked`.

## 8. Property coverage
No issue. All 7 properties are mapped; every clause has a rule stating it in full:
- `transfer_conserves_ttokens`: sum conservation (`transferConservesTTokenSum`, ghost over all keys) and the
  self-transfer clause (`selfTransferKeepsCallerBalance`).
- `transfer_moves_exactly_from_caller_to_recipient`: exact debit, exact credit, unchanged third-party tBalance,
  unchanged assetBalance/balanceOf for every address, unchanged totalSupply.
- `only_owner_can_debit_ttokens`: clause 1 parametric over all Wrapper methods; clauses 2 and 3 asserted separately
  (method is unwrap/redeem; caller's shares and totalSupply both decrease).
- `only_owner_can_debit_assets`: decrease only by `u`'s own deposit, increase only by `u`'s own redeem, all `u`.
- `ttoken_supply_changes_only_via_market`: both sums, parametric, unchanged outside deposit/redeem.
- `market_conversion_never_favors_caller`: exact debit of `a`, mint bound `added*rate <= a*1e18` (equivalent to
  `added <= floor(a*1e18/rate)` for integer `added`, `rate > 0`; deposit reverts at rate 0), redeem bound
  `paid*1e18 <= removed*rate` (equivalent to `paid <= floor(removed*rate/1e18)`), and non-increase of the 1e18-scaled
  combined value over deposit and redeem (the filter is exactly the clause's scope). No tolerance is introduced.
- `transfer_cannot_be_blocked`: as in criterion 4.
Nothing is left to another unit. `@property` tags match `property_rules.json` (13 rules, same mapping).

## Required changes
None.
