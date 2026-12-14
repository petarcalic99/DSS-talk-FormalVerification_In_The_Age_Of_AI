// Token ledgers component: tToken ledger (tBalance), asset ledger (assetBalance),
// ERC-20 style tToken transfers and the fixed-rate market (deposit / redeem).
import "summaries/Wrapper_base_summaries.spec";
import "summaries/Wrapper_call_resolution.spec";

methods {
    function tBalance(address) external returns (uint256) envfree;
    function assetBalance(address) external returns (uint256) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function totalSupply() external returns (uint256) envfree;
    function rate() external returns (uint256) envfree;
}

definition ONE_E18() returns mathint = 10^18;

definition isMarketMethod(method f) returns bool =
    f.selector == sig:deposit(uint256).selector ||
    f.selector == sig:redeem(uint256).selector;

// ---------------------------------------------------------------------------
// Ghost sums of the two ledgers, maintained by store hooks. Only differences of
// these sums (pre vs post state within one rule) are asserted, so their initial
// value does not matter.
// ---------------------------------------------------------------------------
ghost mathint sumTBalance;
ghost mathint sumAssetBalance;

hook Sstore tBalance[KEY address a] uint256 newVal (uint256 oldVal) {
    sumTBalance = sumTBalance + newVal - oldVal;
}

hook Sstore assetBalance[KEY address a] uint256 newVal (uint256 oldVal) {
    sumAssetBalance = sumAssetBalance + newVal - oldVal;
}

// ---------------------------------------------------------------------------
// transfer_conserves_ttokens
// ---------------------------------------------------------------------------

/// @property transfer_conserves_ttokens
rule transferConservesTTokenSum(address to, uint256 t) {
    env e;
    mathint sumBefore = sumTBalance;
    transferTokens(e, to, t);
    assert sumTBalance == sumBefore, "transferTokens changed the sum of tBalance";
}

/// @property transfer_conserves_ttokens
rule selfTransferKeepsCallerBalance(uint256 t) {
    env e;
    uint256 before = tBalance(e.msg.sender);
    transferTokens(e, e.msg.sender, t);
    assert tBalance(e.msg.sender) == before, "self-transfer changed the caller's tBalance";
}

// ---------------------------------------------------------------------------
// transfer_moves_exactly_from_caller_to_recipient
// ---------------------------------------------------------------------------

/// @property transfer_moves_exactly_from_caller_to_recipient
rule transferMovesExactly(address to, uint256 t, address u, address v) {
    env e;
    // premise of the property: a transfer to a different account
    require to != e.msg.sender, "property premise: to != msg.sender";
    // u ranges over every account other than the two parties (premise "no other tBalance")
    require u != e.msg.sender && u != to, "u is an account other than sender and recipient";

    mathint senderBefore = tBalance(e.msg.sender);
    mathint toBefore = tBalance(to);
    mathint uTBefore = tBalance(u);
    mathint vAssetBefore = assetBalance(v);
    mathint vSharesBefore = balanceOf(v);
    mathint supplyBefore = totalSupply();

    transferTokens(e, to, t);

    assert tBalance(e.msg.sender) == senderBefore - t, "sender not debited by exactly t";
    assert tBalance(to) == toBefore + t, "recipient not credited by exactly t";
    assert tBalance(u) == uTBefore, "a third party's tBalance changed";
    assert assetBalance(v) == vAssetBefore, "an assetBalance changed";
    assert balanceOf(v) == vSharesBefore, "a share balance changed";
    assert totalSupply() == supplyBefore, "totalSupply changed";
}

// ---------------------------------------------------------------------------
// only_owner_can_debit_ttokens
// ---------------------------------------------------------------------------

/// @property only_owner_can_debit_ttokens
rule onlyOwnerCanDebitTTokens(method f, address u) {
    env e;
    calldataarg args;
    // the property quantifies over u != address(this)
    require u != currentContract, "property premise: u != address(this)";

    uint256 before = tBalance(u);
    f(e, args);
    uint256 after = tBalance(u);

    assert after < before => e.msg.sender == u, "tBalance[u] decreased by a call not made by u";
}

/// @property only_owner_can_debit_ttokens
rule wrapperTBalanceDecreasesOnlyWithShareBurn(method f) {
    env e;
    calldataarg args;
    // Wrapper contains no CALL/DELEGATECALL/STATICCALL instruction (src/Wrapper.sol makes no
    // external calls at all), so the Wrapper can never be msg.sender of one of its own entry points.
    require e.msg.sender != currentContract, "Wrapper makes no external calls, so it is never its own msg.sender";

    uint256 wrapperBefore = tBalance(currentContract);
    uint256 sharesBefore = balanceOf(e.msg.sender);
    uint256 supplyBefore = totalSupply();
    f(e, args);
    uint256 wrapperAfter = tBalance(currentContract);
    uint256 sharesAfter = balanceOf(e.msg.sender);
    uint256 supplyAfter = totalSupply();

    assert wrapperAfter < wrapperBefore =>
        (f.selector == sig:unwrap(uint256).selector || f.selector == sig:redeem(uint256).selector),
        "wrapper's tBalance decreased outside unwrap/redeem";
    assert wrapperAfter < wrapperBefore => (sharesAfter < sharesBefore && supplyAfter < supplyBefore),
        "wrapper's tBalance decreased without a burn of the caller's shares";
}

// ---------------------------------------------------------------------------
// only_owner_can_debit_assets
// ---------------------------------------------------------------------------

/// @property only_owner_can_debit_assets
rule assetDebitOnlyBySelfViaDeposit(method f, address u) {
    env e;
    calldataarg args;
    uint256 before = assetBalance(u);
    f(e, args);
    uint256 after = assetBalance(u);
    assert after < before => (e.msg.sender == u && f.selector == sig:deposit(uint256).selector),
        "assetBalance[u] decreased other than by u's own deposit";
}

/// @property only_owner_can_debit_assets
rule assetCreditOnlyToSelfViaRedeem(method f, address u) {
    env e;
    calldataarg args;
    uint256 before = assetBalance(u);
    f(e, args);
    uint256 after = assetBalance(u);
    assert after > before => (e.msg.sender == u && f.selector == sig:redeem(uint256).selector),
        "assetBalance[u] increased other than by u's own redeem";
}

// ---------------------------------------------------------------------------
// ttoken_supply_changes_only_via_market
// ---------------------------------------------------------------------------

/// @property ttoken_supply_changes_only_via_market
rule tTokenSupplyChangesOnlyViaMarket(method f) {
    env e;
    calldataarg args;
    mathint before = sumTBalance;
    f(e, args);
    assert !isMarketMethod(f) => sumTBalance == before, "sum of tBalance changed outside deposit/redeem";
}

/// @property ttoken_supply_changes_only_via_market
rule assetSupplyChangesOnlyViaMarket(method f) {
    env e;
    calldataarg args;
    mathint before = sumAssetBalance;
    f(e, args);
    assert !isMarketMethod(f) => sumAssetBalance == before, "sum of assetBalance changed outside deposit/redeem";
}

// ---------------------------------------------------------------------------
// market_conversion_never_favors_caller
// ---------------------------------------------------------------------------

/// @property market_conversion_never_favors_caller
rule depositRoundsAgainstCaller(uint256 a) {
    env e;
    mathint assetsBefore = assetBalance(e.msg.sender);
    mathint backingBefore = tBalance(currentContract);
    deposit(e, a);
    mathint added = tBalance(currentContract) - backingBefore;
    assert assetBalance(e.msg.sender) == assetsBefore - a, "deposit did not debit exactly a assets";
    // added <= a*1e18/rate, stated without division: added * rate <= a * 1e18
    assert added * rate() <= a * ONE_E18(), "deposit added more than a*1e18/rate tTokens to the backing";
}

/// @property market_conversion_never_favors_caller
rule redeemRoundsAgainstCaller(uint256 shares) {
    env e;
    mathint assetsBefore = assetBalance(e.msg.sender);
    mathint backingBefore = tBalance(currentContract);
    redeem(e, shares);
    mathint paid = assetBalance(e.msg.sender) - assetsBefore;
    mathint removed = backingBefore - tBalance(currentContract);
    // paid <= removed*rate/1e18, stated without division: paid * 1e18 <= removed * rate
    assert paid * ONE_E18() <= removed * rate(), "redeem paid more than (tTokens removed)*rate/1e18 assets";
}

/// @property market_conversion_never_favors_caller
rule marketNeverIncreasesCombinedValue(method f) filtered {
    // the property's third clause is about deposit and redeem only
    f -> f.selector == sig:deposit(uint256).selector || f.selector == sig:redeem(uint256).selector
} {
    env e;
    calldataarg args;
    // value (scaled by 1e18) = sum(assetBalance)*1e18 + sum(tBalance)*rate
    mathint valueBefore = sumAssetBalance * ONE_E18() + sumTBalance * rate();
    f(e, args);
    mathint valueAfter = sumAssetBalance * ONE_E18() + sumTBalance * rate();
    assert valueAfter <= valueBefore, "a market conversion increased the combined asset value of the ledgers";
}

// ---------------------------------------------------------------------------
// transfer_cannot_be_blocked
// ---------------------------------------------------------------------------

/// @property transfer_cannot_be_blocked
rule transferCannotBeBlocked(address to, uint256 t) {
    env e;
    // premises of the property
    require tBalance(e.msg.sender) >= t, "property premise: caller holds at least t";
    require e.msg.value == 0, "property premise: msg.value == 0";

    // the only excluded revert: tBalance[to] + t overflows (impossible for a self-transfer,
    // where the credit restores the just-debited balance)
    bool toOverflows = to != e.msg.sender && tBalance(to) + t > max_uint256;

    transferTokens@withrevert(e, to, t);
    assert lastReverted => toOverflows, "transferTokens reverted for a funded caller without overflow";
}
