// Share accounting component of Wrapper (unit: share-accounting).
// Notation in comments: S = totalSupply, V = tBalance[address(this)] = totalVaultShares(),
// vs = virtualShares, r = rate, SCALE = 1e18. Share price = (V + 1) / (S + vs).
//
// MODELLING DECISION (funded ledgers). Wrapper has no function that credits tBalance or
// assetBalance from nothing, so on the literal deployed contract every ledger stays zero
// forever and every property holds trivially. Following the contract's own NatSpec (the
// tToken ledger, asset ledger and market "live inside this contract" as stand-ins for real
// tokens), the rules start from arbitrary funded ledgers constrained only by the proven
// structural invariants and by stand-in token conservation: the tTokens of the accounts a
// rule involves (plus the wrapper) sum to at most 2^256-1, as balances of one uint256-supply
// token must (`requireTTokenConservation`). Accounts a counterexample never reads can be
// taken as holding zero tTokens, so each witness respects conservation of the whole ledger.
// VERIFIED results over-approximate the reachable start states; every finding is reachable
// only under this model (see property_rules.json and the commentary).
import "summaries/Wrapper_base_summaries.spec";
import "summaries/Wrapper_call_resolution.spec";
// Structural invariants (owned by the `invariants` unit). Its methods block already
// declares totalSupply, balanceOf, rate and virtualShares as envfree.
import "invariants.spec";

methods {
    function SCALE() external returns (uint256) envfree;
    function totalVaultShares() external returns (uint256) envfree;
    function tBalance(address) external returns (uint256) envfree;
    function assetBalance(address) external returns (uint256) envfree;
    function previewWrap(uint256) external returns (uint256) envfree;
    function previewUnwrap(uint256) external returns (uint256) envfree;
    function previewDeposit(uint256) external returns (uint256) envfree;
    function previewRedeem(uint256) external returns (uint256) envfree;
}

/*//////////////////////////////////////////////////////////////
                         Helpers
//////////////////////////////////////////////////////////////*/

// floor(s * (V + 1) / (S + vs)) evaluated in mathint (no overflow): what unwrap(s) pays
// in the current state. Callers establish S + vs > 0 via deploymentParametersSane.
function unwrapValue(mathint s) returns mathint {
    return s * (totalVaultShares() + 1) / (totalSupply() + virtualShares());
}

// Value of account a, in units of (tTokens * rate) = (assets * 1e18): tTokens, plus assets
// valued at the fixed rate, plus the tTokens its shares currently redeem for.
function accountValue(address a) returns mathint {
    return tBalance(a) * rate() + assetBalance(a) * SCALE() + unwrapValue(balanceOf(a)) * rate();
}

// Attacker's front-running call: one of wrap / deposit / transferTokens to the wrapper.
function frontRun(env ea, uint8 kind, uint256 amount) {
    if (kind == 0) {
        wrap(ea, amount);
    } else if (kind == 1) {
        deposit(ea, amount);
    } else {
        transferTokens(ea, currentContract, amount);
    }
    return;
}

// Attacker's back-running exit: unwrap or redeem of (some of) its shares.
function backRun(env ea, bool useRedeem, uint256 shares) {
    if (useRedeem) {
        redeem(ea, shares);
    } else {
        unwrap(ea, shares);
    }
    return;
}

/*//////////////////////////////////////////////////////////////
                    all_shares_are_backed
//////////////////////////////////////////////////////////////*/

/// @property all_shares_are_backed
invariant allSharesAreBacked()
    previewUnwrap(totalSupply()) <= totalVaultShares()
    {
        // Deployer premise (application.json, actor "Deployer"), via invariants.spec.
        preserved {
            requireDeploymentParametersSane();
        }
    }

// Note: the overflow-free form S*(V+1) < (V+1)*(S+vs) is not stated as a second invariant:
// given vs >= 1 it is an arithmetic tautology (floor(S*(V+1)/(S+vs)) <= V iff S < S+vs), and
// rule_sanity flagged it as such in run 2. Solvency therefore rests on vs >= 1 alone.

/*//////////////////////////////////////////////////////////////
                    share_price_never_decreases
//////////////////////////////////////////////////////////////*/

/// @property share_price_never_decreases
rule sharePriceNeverDecreases(env e, method f, calldataarg args) {
    // Wrapper contains no external call of any kind (no call/delegatecall/staticcall/
    // interface call in src/Wrapper.sol), so address(this) can never be msg.sender of a
    // call into Wrapper; the same justification is used in invariants.spec.
    require e.msg.sender != currentContract, "Wrapper makes no external calls, so it is never its own msg.sender";

    mathint vs = virtualShares();
    mathint S = totalSupply();
    mathint V = totalVaultShares();

    f(e, args);

    mathint S2 = totalSupply();
    mathint V2 = totalVaultShares();

    assert (V2 + 1) * (S + vs) >= (V + 1) * (S2 + vs), "backing per share decreased";
}

/*//////////////////////////////////////////////////////////////
                    round_trip_never_profits
//////////////////////////////////////////////////////////////*/

/// @property round_trip_never_profits
rule roundTripWrapUnwrap(env e, uint256 t) {
    uint256 tBefore = tBalance(e.msg.sender);
    uint256 m = wrap(e, t);
    uint256 out = unwrap(e, m);
    assert out <= t, "wrap then unwrap returned more tTokens than wrapped";
    assert tBalance(e.msg.sender) <= tBefore, "wrap then unwrap increased the caller's tTokens";
}

/// @property round_trip_never_profits
rule roundTripDepositRedeem(env e, uint256 a) {
    uint256 aBefore = assetBalance(e.msg.sender);
    uint256 m = deposit(e, a);
    uint256 out = redeem(e, m);
    assert out <= a, "deposit then redeem returned more assets than deposited";
    assert assetBalance(e.msg.sender) <= aBefore, "deposit then redeem increased the caller's assets";
}

/// @property round_trip_never_profits
rule roundTripDepositUnwrap(env e, uint256 a) {
    uint256 m = deposit(e, a); // reverts (path dropped) when rate == 0, so the bound below is defined
    mathint tPaid = a * SCALE() / rate(); // floor(a * 1e18 / rate), the property's bound
    uint256 out = unwrap(e, m);
    assert out <= tPaid, "deposit then unwrap returned more than floor(a*1e18/rate) tTokens";
}

/// @property round_trip_never_profits
rule roundTripWrapRedeem(env e, uint256 t) {
    mathint aWorth = t * rate() / SCALE(); // floor(t * rate / 1e18), the property's bound
    uint256 m = wrap(e, t);
    uint256 out = redeem(e, m);
    assert out <= aWorth, "wrap then redeem returned more than floor(t*rate/1e18) assets";
}

/// @property round_trip_never_profits
rule roundTripUnwrapWrap(env e, uint256 s) {
    uint256 tOut = unwrap(e, s);
    uint256 m = wrap(e, tOut);
    assert m <= s, "unwrap then wrap of the returned tTokens minted more shares than burned";
}

/*//////////////////////////////////////////////////////////////
                depositor_loss_bounded_by_rounding
//////////////////////////////////////////////////////////////*/

// t := the tTokens the call adds to the backing (V' - V). Post-call price p' = (V'+1)/(S'+vs).
// Claim: unwrap(m) pays >= t - p' - 1  <=>  (out - t + 1) * (S'+vs) + (V'+1) >= 0, S'+vs > 0.

/// @property depositor_loss_bounded_by_rounding
rule depositorLossBoundedWrap(env e, uint256 t) {
    requireReachable(e.msg.sender); // proven invariants + deployer premise (S' + vs > 0)
    mathint V = totalVaultShares();
    uint256 m = wrap(e, t);
    mathint S1 = totalSupply();
    mathint V1 = totalVaultShares();
    mathint added = V1 - V;
    mathint vs = virtualShares();
    uint256 out = unwrap@withrevert(e, m);
    bool reverted = lastReverted;
    assert !reverted => (out - added + 1) * (S1 + vs) + (V1 + 1) >= 0,
        "depositor (wrap) lost more than one share's value plus one tToken";
}

/// @property depositor_loss_bounded_by_rounding
rule depositorLossBoundedDeposit(env e, uint256 a) {
    requireReachable(e.msg.sender); // proven invariants + deployer premise (S' + vs > 0)
    mathint V = totalVaultShares();
    uint256 m = deposit(e, a);
    mathint S1 = totalSupply();
    mathint V1 = totalVaultShares();
    mathint added = V1 - V;
    mathint vs = virtualShares();
    uint256 out = unwrap@withrevert(e, m);
    bool reverted = lastReverted;
    assert !reverted => (out - added + 1) * (S1 + vs) + (V1 + 1) >= 0,
        "depositor (deposit) lost more than one share's value plus one tToken";
}

// "can be unwrapped": the unwrap of the freshly minted shares does not revert. The only
// exclusion is an overflow of the caller's own tBalance credit (as in holder_can_always_exit).
/// @property depositor_loss_bounded_by_rounding
rule depositorCanUnwrapMintedWrap(env e, uint256 t) {
    requireReachable(e.msg.sender); // proven invariants + deployer premise (S' + vs > 0)
    uint256 m = wrap(e, t);
    mathint owed = unwrapValue(m);
    bool ownCreditOverflow = tBalance(e.msg.sender) + owed > max_uint256;
    unwrap@withrevert(e, m);
    assert lastReverted => ownCreditOverflow, "minted shares (wrap) cannot be unwrapped";
}

/// @property depositor_loss_bounded_by_rounding
rule depositorCanUnwrapMintedDeposit(env e, uint256 a) {
    requireReachable(e.msg.sender); // proven invariants + deployer premise (S' + vs > 0)
    uint256 m = deposit(e, a);
    mathint owed = unwrapValue(m);
    bool ownCreditOverflow = tBalance(e.msg.sender) + owed > max_uint256;
    unwrap@withrevert(e, m);
    assert lastReverted => ownCreditOverflow, "minted shares (deposit) cannot be unwrapped";
}

/*//////////////////////////////////////////////////////////////
                    holder_can_always_exit
//////////////////////////////////////////////////////////////*/

// Funded-ledger model (see the header): the tTokens of the distinct accounts a, b and the
// wrapper sum to at most 2^256-1, as the balances of one token with a uint256 supply must.
// This is a modelling assumption, not a proven invariant: Wrapper itself never bounds the sum.
function requireTTokenConservation(address a, address b) {
    mathint ownA = a == currentContract ? 0 : tBalance(a);
    mathint ownB = (b == currentContract || b == a) ? 0 : tBalance(b);
    require tBalance(currentContract) + ownA + ownB <= max_uint256,
        "funded-ledger model: stand-in tToken balances fit one uint256 total supply";
    return;
}

// Reachable-state facts, all from invariants.spec or this spec.
function requireReachable(address u) {
    requireTTokenConservation(u, u);
    requireDeploymentParametersSane(); // deployer premise + rule deploymentParametersSane
    requireInvariant totalSupplyEqualsSumOfBalances();
    requireInvariant shareBalanceMirror(u);
    requireInvariant balanceAtMostTotalSupply(u);
    requireInvariant wrapperHoldsNoOwnShares();
    return;
}

// Same for two accounts (attacker and victim, holder and other actor): with both ghost
// mirrors tied to storage, usum gives balanceOf[a] + balanceOf[b] <= totalSupply for a != b.
function requireReachable2(address a, address b) {
    requireReachable(a);
    requireTTokenConservation(a, b);
    requireInvariant shareBalanceMirror(b);
    requireInvariant balanceAtMostTotalSupply(b);
    return;
}

/// @property holder_can_always_exit
rule holderCanAlwaysUnwrap(env e, uint256 s) {
    address u = e.msg.sender;
    requireReachable(u);
    require e.msg.value == 0, "property premise: msg.value == 0";
    require balanceOf(u) >= s, "property premise: balanceOf[u] >= s";
    mathint owed = unwrapValue(s);
    bool ownCreditOverflow = tBalance(u) + owed > max_uint256;
    unwrap@withrevert(e, s);
    assert lastReverted => ownCreditOverflow, "holder cannot unwrap";
}

/// @property holder_can_always_exit
rule holderCanAlwaysRedeem(env e, uint256 s) {
    address u = e.msg.sender;
    requireReachable(u);
    require e.msg.value == 0, "property premise: msg.value == 0";
    require balanceOf(u) >= s, "property premise: balanceOf[u] >= s";
    mathint owedAssets = unwrapValue(s) * rate() / SCALE();
    bool ownCreditOverflow = assetBalance(u) + owedAssets > max_uint256;
    redeem@withrevert(e, s);
    assert lastReverted => ownCreditOverflow, "holder cannot redeem";
}

// Sequence clause: another actor's call (any method, any arguments) never turns an exit
// that works into one that reverts.
/// @property holder_can_always_exit
rule othersCannotBlockUnwrap(env e, env eo, method f, calldataarg args, uint256 s) {
    address u = e.msg.sender;
    requireReachable2(u, eo.msg.sender);
    require eo.msg.sender != u, "property premise: the prior call is by another actor";
    require u != currentContract && eo.msg.sender != currentContract,
        "Wrapper makes no external calls, so it is never msg.sender";
    require e.msg.value == 0, "property premise: msg.value == 0";
    require balanceOf(u) >= s, "property premise: balanceOf[u] >= s";
    storage init = lastStorage;
    unwrap@withrevert(e, s) at init;
    bool exitWorkedBefore = !lastReverted;
    f(eo, args) at init;
    // Post-state: the proven invariants (totalSupplyEqualsSumOfBalances, shareBalanceMirror,
    // balanceAtMostTotalSupply, wrapperHoldsNoOwnShares) are inductive, so they hold again.
    // tToken conservation is NOT inductive here (deposit mints into tBalance[this]); it is
    // re-required as the funded-ledger modelling assumption: a real token's mint reverts on
    // supply overflow. On the other paths it is unchanged or reduced anyway: unwrap, wrap and
    // transferTokens only move tTokens between accounts, and redeem burns them.
    requireReachable2(u, eo.msg.sender);
    mathint owed = unwrapValue(s);
    bool ownCreditOverflow = tBalance(u) + owed > max_uint256;
    unwrap@withrevert(e, s);
    assert exitWorkedBefore => (!lastReverted || ownCreditOverflow), "another actor blocked the unwrap";
}

/// @property holder_can_always_exit
rule othersCannotBlockRedeem(env e, env eo, method f, calldataarg args, uint256 s) {
    address u = e.msg.sender;
    requireReachable2(u, eo.msg.sender);
    require eo.msg.sender != u, "property premise: the prior call is by another actor";
    require u != currentContract && eo.msg.sender != currentContract,
        "Wrapper makes no external calls, so it is never msg.sender";
    require e.msg.value == 0, "property premise: msg.value == 0";
    require balanceOf(u) >= s, "property premise: balanceOf[u] >= s";
    storage init = lastStorage;
    redeem@withrevert(e, s) at init;
    bool exitWorkedBefore = !lastReverted;
    f(eo, args) at init;
    // Post-state: the proven invariants (totalSupplyEqualsSumOfBalances, shareBalanceMirror,
    // balanceAtMostTotalSupply, wrapperHoldsNoOwnShares) are inductive, so they hold again.
    // tToken conservation is NOT inductive here (deposit mints into tBalance[this]); it is
    // re-required as the funded-ledger modelling assumption: a real token's mint reverts on
    // supply overflow. On the other paths it is unchanged or reduced anyway: unwrap, wrap and
    // transferTokens only move tTokens between accounts, and redeem burns them.
    requireReachable2(u, eo.msg.sender);
    mathint owedAssets = unwrapValue(s) * rate() / SCALE();
    bool ownCreditOverflow = assetBalance(u) + owedAssets > max_uint256;
    redeem@withrevert(e, s);
    assert exitWorkedBefore => (!lastReverted || ownCreditOverflow), "another actor blocked the redeem";
}

// Separate, narrower record (NOT the property): the only other revert causes are the
// overflows of the intermediate products/sums inside previewUnwrap / redeem. No source
// sanctions this exclusion; it only documents what the strict rules above trip on.
/// @property holder_can_always_exit
rule holderUnwrapRevertsOnlyOnOverflow(env e, uint256 s) {
    address u = e.msg.sender;
    requireReachable(u);
    require e.msg.value == 0, "property premise: msg.value == 0";
    require balanceOf(u) >= s, "property premise: balanceOf[u] >= s";
    mathint S = totalSupply();
    mathint V = totalVaultShares();
    mathint vs = virtualShares();
    mathint owed = unwrapValue(s);
    bool ownCreditOverflow = tBalance(u) + owed > max_uint256;
    bool intermediateOverflow = V + 1 > max_uint256 || S + vs > max_uint256 || s * (V + 1) > max_uint256;
    unwrap@withrevert(e, s);
    assert lastReverted => (ownCreditOverflow || intermediateOverflow), "unwrap reverted for another reason";
}

/// @property holder_can_always_exit
rule holderRedeemRevertsOnlyOnOverflow(env e, uint256 s) {
    address u = e.msg.sender;
    requireReachable(u);
    require e.msg.value == 0, "property premise: msg.value == 0";
    require balanceOf(u) >= s, "property premise: balanceOf[u] >= s";
    mathint S = totalSupply();
    mathint V = totalVaultShares();
    mathint vs = virtualShares();
    mathint owed = unwrapValue(s);
    mathint owedAssets = owed * rate() / SCALE();
    bool ownCreditOverflow = assetBalance(u) + owedAssets > max_uint256;
    bool intermediateOverflow = V + 1 > max_uint256 || S + vs > max_uint256 || s * (V + 1) > max_uint256
        || owed * rate() > max_uint256;
    redeem@withrevert(e, s);
    assert lastReverted => (ownCreditOverflow || intermediateOverflow), "redeem reverted for another reason";
}

/*//////////////////////////////////////////////////////////////
                share_operations_only_affect_caller
//////////////////////////////////////////////////////////////*/

/// @property share_operations_only_affect_caller
rule shareOperationsOnlyAffectCaller(env e, method f, calldataarg args, address other)
    filtered {
        // The property is about these four methods only (its own scope).
        f -> f.selector == sig:wrap(uint256).selector
          || f.selector == sig:unwrap(uint256).selector
          || f.selector == sig:deposit(uint256).selector
          || f.selector == sig:redeem(uint256).selector
    }
{
    require other != e.msg.sender, "property premise: every other account";
    uint256 sharesBefore = balanceOf(other);
    uint256 tBefore = tBalance(other);
    uint256 assetsBefore = assetBalance(other);

    f(e, args);

    assert balanceOf(other) == sharesBefore, "another account's shares changed";
    assert assetBalance(other) == assetsBefore, "another account's assets changed";
    assert other != currentContract => tBalance(other) == tBefore, "another account's tTokens changed";
}

/*//////////////////////////////////////////////////////////////
                    previews_match_execution
//////////////////////////////////////////////////////////////*/

/// @property previews_match_execution
rule previewWrapMatches(env e, uint256 t) {
    uint256 quoted = previewWrap(t);
    uint256 sharesBefore = balanceOf(e.msg.sender);
    uint256 minted = wrap(e, t);
    assert minted == quoted, "wrap return differs from previewWrap";
    assert balanceOf(e.msg.sender) - sharesBefore == quoted, "wrap minted a different amount than previewWrap";
}

/// @property previews_match_execution
rule previewDepositMatches(env e, uint256 a) {
    uint256 quoted = previewDeposit(a);
    uint256 sharesBefore = balanceOf(e.msg.sender);
    uint256 minted = deposit(e, a);
    assert minted == quoted, "deposit return differs from previewDeposit";
    assert balanceOf(e.msg.sender) - sharesBefore == quoted, "deposit minted a different amount than previewDeposit";
}

/// @property previews_match_execution
rule previewUnwrapMatches(env e, uint256 s) {
    // The payment is measured as the caller's tBalance change; for msg.sender == address(this)
    // the debit and credit cancel. Wrapper makes no external calls, so it is never msg.sender.
    require e.msg.sender != currentContract, "Wrapper makes no external calls, so it is never its own msg.sender";
    uint256 quoted = previewUnwrap(s);
    uint256 tBefore = tBalance(e.msg.sender);
    uint256 paid = unwrap(e, s);
    assert paid == quoted, "unwrap return differs from previewUnwrap";
    assert tBalance(e.msg.sender) - tBefore == quoted, "unwrap paid a different amount than previewUnwrap";
}

/// @property previews_match_execution
rule previewRedeemMatches(env e, uint256 s) {
    uint256 quoted = previewRedeem(s);
    uint256 aBefore = assetBalance(e.msg.sender);
    uint256 paid = redeem(e, s);
    assert paid == quoted, "redeem return differs from previewRedeem";
    assert assetBalance(e.msg.sender) - aBefore == quoted, "redeem paid a different amount than previewRedeem";
}

/*//////////////////////////////////////////////////////////////
                    sandwich_is_unprofitable
//////////////////////////////////////////////////////////////*/

// Attacker A (ea.msg.sender) front-runs with wrap/deposit/transferTokens(wrapper), victim
// (ev.msg.sender) runs one operation, A back-runs with unwrap/redeem of any amount of its
// shares. A's value (tTokens + assets at the fixed rate + its shares' redeemable tTokens)
// must not increase. Requires: A and the victim are distinct actors (property premise);
// neither is the wrapper (Wrapper makes no external calls, so it is never msg.sender).

function sandwichSetup(env ea, env ev) {
    require ea.msg.sender != ev.msg.sender, "property premise: attacker and victim are different actors";
    require ea.msg.sender != currentContract && ev.msg.sender != currentContract,
        "Wrapper makes no external calls, so it is never its own msg.sender";
    requireReachable2(ea.msg.sender, ev.msg.sender);
    return;
}

/// @property sandwich_is_unprofitable
rule sandwichVictimWrap(env ea, env ev, uint8 kind, uint256 amount, bool useRedeem, uint256 back, uint256 t) {
    sandwichSetup(ea, ev);
    mathint before = accountValue(ea.msg.sender);
    frontRun(ea, kind, amount);
    wrap(ev, t);
    backRun(ea, useRedeem, back);
    assert accountValue(ea.msg.sender) <= before, "sandwich around a victim wrap was profitable";
}

/// @property sandwich_is_unprofitable
rule sandwichVictimDeposit(env ea, env ev, uint8 kind, uint256 amount, bool useRedeem, uint256 back, uint256 a) {
    sandwichSetup(ea, ev);
    mathint before = accountValue(ea.msg.sender);
    frontRun(ea, kind, amount);
    deposit(ev, a);
    backRun(ea, useRedeem, back);
    assert accountValue(ea.msg.sender) <= before, "sandwich around a victim deposit was profitable";
}

/// @property sandwich_is_unprofitable
rule sandwichVictimUnwrap(env ea, env ev, uint8 kind, uint256 amount, bool useRedeem, uint256 back, uint256 s) {
    sandwichSetup(ea, ev);
    mathint before = accountValue(ea.msg.sender);
    frontRun(ea, kind, amount);
    unwrap(ev, s);
    backRun(ea, useRedeem, back);
    assert accountValue(ea.msg.sender) <= before, "sandwich around a victim unwrap was profitable";
}

/// @property sandwich_is_unprofitable
rule sandwichVictimRedeem(env ea, env ev, uint8 kind, uint256 amount, bool useRedeem, uint256 back, uint256 s) {
    sandwichSetup(ea, ev);
    mathint before = accountValue(ea.msg.sender);
    frontRun(ea, kind, amount);
    redeem(ev, s);
    backRun(ea, useRedeem, back);
    assert accountValue(ea.msg.sender) <= before, "sandwich around a victim redeem was profitable";
}

// Narrower record (one rule per victim operation): the attacker starts with no shares, so
// any gain comes from the sandwich itself rather than from shares it already held.
/// @property sandwich_is_unprofitable
rule sandwichFromNoSharesWrap(env ea, env ev, uint8 kind, uint256 amount, bool useRedeem, uint256 back, uint256 x) {
    sandwichSetup(ea, ev);
    require balanceOf(ea.msg.sender) == 0, "narrower case: attacker holds no shares before the front-run";
    mathint before = accountValue(ea.msg.sender);
    frontRun(ea, kind, amount);
    wrap(ev, x);
    backRun(ea, useRedeem, back);
    assert accountValue(ea.msg.sender) <= before, "sandwich from zero shares around a victim wrap was profitable";
}

/// @property sandwich_is_unprofitable
rule sandwichFromNoSharesDeposit(env ea, env ev, uint8 kind, uint256 amount, bool useRedeem, uint256 back, uint256 x) {
    sandwichSetup(ea, ev);
    require balanceOf(ea.msg.sender) == 0, "narrower case: attacker holds no shares before the front-run";
    mathint before = accountValue(ea.msg.sender);
    frontRun(ea, kind, amount);
    deposit(ev, x);
    backRun(ea, useRedeem, back);
    assert accountValue(ea.msg.sender) <= before, "sandwich from zero shares around a victim deposit was profitable";
}

// Exit-side, attacker starting with no shares: split per front-run and back-run choice
// (the combined rules timed out in runs 2 and 3). Only the donation front-runs reach a
// verdict (VERIFIED, run 4). The wrap/deposit front-run splits timed out in runs 4 and 5
// (jobs 37490660..., 48d75ee6..., the second with -splitParallel) and were removed as a
// prover limitation: the exit-side zero-share sandwich with a wrap/deposit front run is UNPROVEN.




/// @property sandwich_is_unprofitable
rule sandwichFromNoSharesUnwrap_Donate_Unwrap(env ea, env ev, uint256 amount, uint256 back, uint256 x) {
    sandwichSetup(ea, ev);
    require balanceOf(ea.msg.sender) == 0, "narrower case: attacker holds no shares before the front-run";
    mathint before = accountValue(ea.msg.sender);
    transferTokens(ea, currentContract, amount);
    unwrap(ev, x);
    unwrap(ea, back);
    assert accountValue(ea.msg.sender) <= before, "zero-share sandwich around a victim unwrap was profitable";
}

/// @property sandwich_is_unprofitable
rule sandwichFromNoSharesUnwrap_Donate_Redeem(env ea, env ev, uint256 amount, uint256 back, uint256 x) {
    sandwichSetup(ea, ev);
    require balanceOf(ea.msg.sender) == 0, "narrower case: attacker holds no shares before the front-run";
    mathint before = accountValue(ea.msg.sender);
    transferTokens(ea, currentContract, amount);
    unwrap(ev, x);
    redeem(ea, back);
    assert accountValue(ea.msg.sender) <= before, "zero-share sandwich around a victim unwrap was profitable";
}





/// @property sandwich_is_unprofitable
rule sandwichFromNoSharesRedeem_Donate_Unwrap(env ea, env ev, uint256 amount, uint256 back, uint256 x) {
    sandwichSetup(ea, ev);
    require balanceOf(ea.msg.sender) == 0, "narrower case: attacker holds no shares before the front-run";
    mathint before = accountValue(ea.msg.sender);
    transferTokens(ea, currentContract, amount);
    redeem(ev, x);
    unwrap(ea, back);
    assert accountValue(ea.msg.sender) <= before, "zero-share sandwich around a victim redeem was profitable";
}

/// @property sandwich_is_unprofitable
rule sandwichFromNoSharesRedeem_Donate_Redeem(env ea, env ev, uint256 amount, uint256 back, uint256 x) {
    sandwichSetup(ea, ev);
    require balanceOf(ea.msg.sender) == 0, "narrower case: attacker holds no shares before the front-run";
    mathint before = accountValue(ea.msg.sender);
    transferTokens(ea, currentContract, amount);
    redeem(ev, x);
    redeem(ea, back);
    assert accountValue(ea.msg.sender) <= before, "zero-share sandwich around a victim redeem was profitable";
}

/*//////////////////////////////////////////////////////////////
                donation_cannot_zero_a_deposit
//////////////////////////////////////////////////////////////*/

// Attacker's preparation: wrapping and/or transferring tTokens to the wrapper, in either order
// (an amount of 0 skips that step).
function attackerPrepares(env ea, bool donateFirst, uint256 wrapAmount, uint256 donation) {
    if (donateFirst) {
        transferTokens(ea, currentContract, donation);
        wrap(ea, wrapAmount);
    } else {
        wrap(ea, wrapAmount);
        transferTokens(ea, currentContract, donation);
    }
    return;
}

function donationSetup(env ea, env ev) {
    require ea.msg.sender != ev.msg.sender, "property premise: attacker and victim are different actors";
    require ea.msg.sender != currentContract && ev.msg.sender != currentContract,
        "Wrapper makes no external calls, so it is never its own msg.sender";
    requireReachable2(ev.msg.sender, ea.msg.sender);
    return;
}

// Causal form: in the same start state the victim's wrap alone mints > 0 shares (and adds
// > 0 tTokens); after the attacker's wrap and/or donation it must still mint > 0.
/// @property donation_cannot_zero_a_deposit
rule donationCannotZeroWrap(env ea, env ev, bool donateFirst, uint256 wrapAmount, uint256 donation, uint256 t) {
    donationSetup(ea, ev);
    storage init = lastStorage;
    mathint V0 = totalVaultShares();
    uint256 mintedAlone = wrap(ev, t) at init;
    require mintedAlone > 0 && totalVaultShares() - V0 > 0,
        "property scenario: without the attack the victim's call adds t > 0 and mints shares";
    if (donateFirst) {
        transferTokens(ea, currentContract, donation) at init;
        wrap(ea, wrapAmount);
    } else {
        wrap(ea, wrapAmount) at init;
        transferTokens(ea, currentContract, donation);
    }
    mathint V = totalVaultShares();
    uint256 minted = wrap(ev, t);
    require totalVaultShares() - V > 0, "property premise: the victim's call adds t > 0 tTokens to the backing";
    assert minted > 0, "attacker's wrap/donation made the victim's wrap mint zero shares";
}

// Causal form: in the same start state the victim's deposit alone mints > 0 shares (and adds
// > 0 tTokens); after the attacker's wrap and/or donation it must still mint > 0.
/// @property donation_cannot_zero_a_deposit
rule donationCannotZeroDeposit(env ea, env ev, bool donateFirst, uint256 wrapAmount, uint256 donation, uint256 a) {
    donationSetup(ea, ev);
    storage init = lastStorage;
    mathint V0 = totalVaultShares();
    uint256 mintedAlone = deposit(ev, a) at init;
    require mintedAlone > 0 && totalVaultShares() - V0 > 0,
        "property scenario: without the attack the victim's call adds t > 0 and mints shares";
    if (donateFirst) {
        transferTokens(ea, currentContract, donation) at init;
        wrap(ea, wrapAmount);
    } else {
        wrap(ea, wrapAmount) at init;
        transferTokens(ea, currentContract, donation);
    }
    mathint V = totalVaultShares();
    uint256 minted = deposit(ev, a);
    require totalVaultShares() - V > 0, "property premise: the victim's call adds t > 0 tTokens to the backing";
    assert minted > 0, "attacker's wrap/donation made the victim's deposit mint zero shares";
}

// The property's highlighted case: the empty starting state (a specialisation of the above).
/// @property donation_cannot_zero_a_deposit
rule donationCannotZeroWrapFromEmpty(env ea, env ev, bool donateFirst, uint256 wrapAmount, uint256 donation, uint256 t) {
    donationSetup(ea, ev);
    require totalSupply() == 0 && totalVaultShares() == 0, "property's highlighted case: the empty state";
    attackerPrepares(ea, donateFirst, wrapAmount, donation);
    mathint V = totalVaultShares();
    uint256 minted = wrap(ev, t);
    require totalVaultShares() - V > 0, "property premise: the victim's call adds t > 0 tTokens to the backing";
    assert minted > 0, "victim's wrap succeeded but minted zero shares (empty start)";
}

/// @property donation_cannot_zero_a_deposit
rule donationCannotZeroDepositFromEmpty(env ea, env ev, bool donateFirst, uint256 wrapAmount, uint256 donation, uint256 a) {
    donationSetup(ea, ev);
    require totalSupply() == 0 && totalVaultShares() == 0, "property's highlighted case: the empty state";
    attackerPrepares(ea, donateFirst, wrapAmount, donation);
    mathint V = totalVaultShares();
    uint256 minted = deposit(ev, a);
    require totalVaultShares() - V > 0, "property premise: the victim's call adds t > 0 tTokens to the backing";
    assert minted > 0, "victim's deposit succeeded but minted zero shares (empty start)";
}
