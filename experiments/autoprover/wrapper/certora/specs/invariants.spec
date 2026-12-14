// Structural invariants for Wrapper (unit: invariants).
// Owned by the `invariants` generator; component specs may import this file
// and `requireInvariant` the invariants below.
import "summaries/Wrapper_base_summaries.spec";
import "summaries/Wrapper_call_resolution.spec";

methods {
    function totalSupply() external returns (uint256) envfree;
    function balanceOf(address) external returns (uint256) envfree;
    function rate() external returns (uint256) envfree;
    function virtualShares() external returns (uint256) envfree;
}

/*//////////////////////////////////////////////////////////////
          Ghost mirror of the share ledger (balanceOf)
//////////////////////////////////////////////////////////////*/

// Exact mirror of `balanceOf`, written by every store to the mapping. Needed only
// because CVL can sum ghost mappings but not storage mappings (expr.html,
// "Ghost Mapping Sums"); its agreement with storage is itself proven below
// (`shareBalanceMirror`), so it is never assumed.
ghost mapping(address => uint256) balanceGhost {
    // A freshly created contract has all-zero storage, and the constructor of
    // Wrapper writes no balance.
    init_state axiom forall address a. balanceGhost[a] == 0;
    // The prover does not derive the sum from the pointwise axiom (run 1 showed
    // a base-step sum of 1 next to an all-zero mapping), so the sum of the
    // all-zero initial mapping is stated as well; it follows from the line above.
    init_state axiom (usum address a. balanceGhost[a]) == 0;
}

hook Sstore balanceOf[KEY address a] uint256 newBalance {
    balanceGhost[a] = newBalance;
}

/// The ghost mirror agrees with storage for every address (helper, proven).
invariant shareBalanceMirror(address a)
    balanceGhost[a] == balanceOf(a);

/*//////////////////////////////////////////////////////////////
                    Share ledger sums up
//////////////////////////////////////////////////////////////*/

/// @property total_supply_equals_sum_of_balances
invariant totalSupplyEqualsSumOfBalances()
    to_mathint(totalSupply()) == (usum address a. balanceGhost[a])
    {
        // Every share-moving entry point writes only balanceOf[msg.sender];
        // the mirror invariant (proven above) ties the ghost's old value for
        // that key to storage, so the usum delta equals the balance delta.
        preserved with (env e) {
            requireInvariant shareBalanceMirror(e.msg.sender);
        }
    }

/// @property total_supply_equals_sum_of_balances
invariant balanceAtMostTotalSupply(address a)
    balanceOf(a) <= totalSupply()
    {
        // Both are proven invariants; the usum keyword gives
        // usum >= every single entry (expr.html, "Ghost Mapping Sums").
        preserved with (env e) {
            requireInvariant shareBalanceMirror(a);
            requireInvariant shareBalanceMirror(e.msg.sender);
            requireInvariant totalSupplyEqualsSumOfBalances();
        }
    }

/*//////////////////////////////////////////////////////////////
                    Deployment parameters
//////////////////////////////////////////////////////////////*/

/// @property deployment_parameters_sane
rule deploymentParametersSane(method f) {
    // Formalized as the induction step of "holds in every state", written as a
    // rule because an invariant's base step cannot be conditioned on the
    // constructor's arguments: they are not in scope of `preserved constructor()`
    // (invariants.html, "Preserved blocks"), and invariants-p1 run 1 showed the
    // base step failing only with constructor arguments _rate = 0 /
    // _virtualShares = 0, which the property's premise excludes.
    // Base step (by the code, not by the prover): the constructor stores its
    // arguments unchanged (`virtualShares = _virtualShares; rate = _rate;`,
    // src/Wrapper.sol:28-31), so right after deployment the premise below holds.
    // Step (this rule): from any state where it holds, every method keeps both
    // values unchanged, hence it holds in every reachable state.
    env e;
    calldataarg args;
    uint256 rateBefore = rate();
    uint256 virtualSharesBefore = virtualShares();
    require rateBefore > 0 && virtualSharesBefore >= 1,
        "deployer premise (application.json, Deployer): constructor called with _rate > 0 and _virtualShares >= 1";

    f(e, args);

    assert rate() == rateBefore && virtualShares() == virtualSharesBefore,
        "no method changes the deployment parameters";
    // With the premise, equality gives rate() > 0 && virtualShares() >= 1 after
    // f, so every preview/conversion denominator is non-zero: rate,
    // totalSupply + virtualShares >= 1, and totalVaultShares() + 1 >= 1
    // (an overflow of the latter reverts with an arithmetic panic, not a
    // division by zero).
}

/// For component specs: assumes the deployment parameters are sane. Justified by
/// the rule `deploymentParametersSane` above (VERIFIED: no method changes them)
/// together with the deployer premise for the constructor arguments. Use it
/// where a component would `requireInvariant` this fact.
function requireDeploymentParametersSane() {
    require currentContract.rate > 0 && currentContract.virtualShares >= 1,
        "rule deploymentParametersSane (invariants.spec) + deployer premise _rate > 0, _virtualShares >= 1";
    return;
}

/*//////////////////////////////////////////////////////////////
                    Wrapper holds no own shares
//////////////////////////////////////////////////////////////*/

/// @property wrapper_holds_no_own_shares
invariant wrapperHoldsNoOwnShares()
    balanceOf(currentContract) == 0
    {
        // Shares are only ever credited to msg.sender (wrap, deposit). For
        // msg.sender to be address(this), Wrapper's own code would have to
        // CALL itself; src/Wrapper.sol contains no external call of any kind
        // (no call, delegatecall, staticcall, transfer or interface call), so
        // msg.sender != address(this) holds for every call into Wrapper.
        preserved with (env e) {
            require e.msg.sender != currentContract, "Wrapper makes no external calls, so it can never be its own msg.sender";
        }
    }
