# Phase 4 reasoning (full mode)

No design document; intent derived from first principles for a share wrapper (proportional shares,
no dilution of existing holders, solvency, unconditional exit, ledger integrity). No hosted property
generator run, so every round was drafted here. Excluded throughout: overflow reverts (Solidity 0.8),
events, full-keccak mapping-slot collisions.

## Share accounting

### Property classes
| Class | Result |
|---|---|
| Value conservation | `all_shares_are_backed` (claims of all shares <= backing). |
| Who absorbs a change in value over time | The only value change between entry and exit is a direct tToken donation to the wrapper (rate is fixed). Intended attribution: accrues pro rata to existing holders, never at their expense -> `share_price_never_decreases`. |
| What going first is worth | `sandwich_is_unprofitable` (attack_vector, stated as absence of a profitable sequence). |
| Which way each division rounds | `round_trip_never_profits` (all four entry/exit path combinations plus unwrap->wrap), `previews_match_execution`, and rounding direction for holders inside `share_price_never_decreases`. |
| Empty state / first participant | Price is (V+1)/(S+virtualShares) and V is movable from outside via `transferTokens(address(this), ..)` -> `donation_cannot_zero_a_deposit`. |
| What must not be blocked | `holder_can_always_exit` (non-revert of unwrap/redeem for any holder, any reachable state, regardless of prior actions of others). Entry blocking (wrap/deposit) judged non-critical: no funds are stranded. |
| Who the attacker is allowed to be | No privileged roles; `rate`/`virtualShares` are immutables set by the trusted deployer. Third-party interference -> `share_operations_only_affect_caller`. |
| Two inputs sharing a key | N/A: only address-keyed mappings (full keccak). |
| Stale external value | N/A: no oracle; rate fixed at deployment; previews read the same state as execution (`previews_match_execution`). |
| Re-entering actor | N/A: no external calls, control never leaves the contract. |
| Fees, splits, intermediaries | N/A: no fees. |
| Lifecycle | N/A: no pause/shutdown states; the only relevant "state" is empty vs. non-empty, covered above. |
| Two roles, one address | Caller == recipient in all share ops by construction; address(this) as a holder covered by structural `wrapper_holds_no_own_shares`. Nothing further. |
| Proportionality requirement | `depositor_loss_bounded_by_rounding`. |

### Rounds
- Round 1: all_shares_are_backed, share_price_never_decreases, round_trip_never_profits, holder_can_always_exit, share_operations_only_affect_caller, sandwich_is_unprofitable, donation_cannot_zero_a_deposit.
- Round 2 ("what did I miss?"): added depositor_loss_bounded_by_rounding (requirement "proportional shares" was only covered from the holders' side) and previews_match_execution (preview/execute discrepancy as integrator-facing arbitrage surface); extended round_trip_never_profits to the mixed deposit->unwrap and wrap->redeem paths. Considered and rejected: "unwrap/redeem only pay against burned shares" (implied by share_price_never_decreases + solvency); "no actor can block another's exit" as separate property (folded into holder_can_always_exit, which quantifies over every reachable state).
- Round 3: nothing new -> stop.

## Token ledgers

### Property classes
| Class | Result |
|---|---|
| Value conservation | `transfer_conserves_ttokens`, `ttoken_supply_changes_only_via_market`. |
| Who absorbs a change in value over time | N/A: fixed-rate market, no accrual inside the ledgers. |
| What going first is worth | N/A at ledger level: transfers and fixed-rate conversions read no price-like state that others can move. |
| Which way each division rounds | `market_conversion_never_favors_caller`. |
| Empty state / first participant | N/A: ledgers have no ratio pricing. |
| What must not be blocked | `transfer_cannot_be_blocked`. |
| Who the attacker is allowed to be | `only_owner_can_debit_ttokens`, `only_owner_can_debit_assets` (requirement "move tTokens only from the caller"). |
| Two inputs sharing a key | N/A: address-keyed mappings only. |
| Stale external value | N/A: rate immutable. |
| Re-entering actor | N/A: no external calls. |
| Fees, splits, intermediaries | N/A: no fees. |
| Lifecycle | N/A: no states. |
| Two roles, one address | Self-transfer (to == msg.sender) covered in `transfer_conserves_ttokens`; transfer to address(this) is a donation, covered by Share accounting's `share_price_never_decreases`. |

### Rounds
- Round 1: transfer_conserves_ttokens, transfer_moves_exactly_from_caller_to_recipient, only_owner_can_debit_ttokens, only_owner_can_debit_assets, market_conversion_never_favors_caller.
- Round 2: added ttoken_supply_changes_only_via_market (no method mints tTokens/assets outside the market, which would dilute every tToken holder) and transfer_cannot_be_blocked (liveness counterpart).
- Round 3: nothing new -> stop.

## Structural invariants
- total_supply_equals_sum_of_balances: load-bearing for solvency and exit rules (rules out balance > totalSupply).
- deployment_parameters_sane: rate > 0, virtualShares >= 1 under the deployer assumption in application.json; kills division-by-zero counterexamples.
- wrapper_holds_no_own_shares: rules out the wrapper holding shares that would be counted in totalSupply but not exitable.
- Considered and rejected: totalSupply <= virtualShares * tBalance[this] (mathematical lemma, not structural; may be introduced in Phase 6 if needed for all_shares_are_backed); assetBalance[this] == 0 (no consequence); sum of tBalance >= tBalance[this] (trivial).
