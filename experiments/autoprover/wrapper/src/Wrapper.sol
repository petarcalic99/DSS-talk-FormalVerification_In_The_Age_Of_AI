// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title Wrapper
/// @notice Wraps a yield-bearing market token ("tToken") into shares, and lets users enter and
///         exit directly with the underlying asset. The tToken ledger, the asset ledger and the
///         market live inside this contract. The market rate is fixed at deployment:
///         minting gives floor(assets * 1e18 / rate) tTokens, redeeming gives
///         floor(tTokens * rate / 1e18) assets.
contract Wrapper {
    uint256 public constant SCALE = 1e18;

    /// Virtual shares added to the supply in the share price.
    uint256 public immutable virtualShares;
    /// Market exchange rate: underlying per tToken, 1e18-scaled.
    uint256 public immutable rate;

    // Wrapper shares.
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;

    // tToken ledger.
    mapping(address => uint256) public tBalance;

    // Underlying asset ledger.
    mapping(address => uint256) public assetBalance;

    constructor(uint256 _virtualShares, uint256 _rate) {
        virtualShares = _virtualShares;
        rate = _rate;
    }

    /// tTokens backing the shares.
    function totalVaultShares() public view returns (uint256) {
        return tBalance[address(this)];
    }

    /// shares = floor(t * (S + virtualShares) / (V + 1))
    function previewWrap(uint256 tTokens) public view returns (uint256) {
        return tTokens * (totalSupply + virtualShares) / (totalVaultShares() + 1);
    }

    /// tTokens = floor(s * (V + 1) / (S + virtualShares))
    function previewUnwrap(uint256 shares) public view returns (uint256) {
        return shares * (totalVaultShares() + 1) / (totalSupply + virtualShares);
    }

    function previewDeposit(uint256 assets) public view returns (uint256) {
        return previewWrap(assets * SCALE / rate);
    }

    function previewRedeem(uint256 shares) public view returns (uint256) {
        return previewUnwrap(shares) * rate / SCALE;
    }

    /// Deposit tTokens, receive shares.
    function wrap(uint256 tTokens) external returns (uint256 shares) {
        shares = previewWrap(tTokens);
        tBalance[msg.sender] -= tTokens;
        tBalance[address(this)] += tTokens;
        balanceOf[msg.sender] += shares;
        totalSupply += shares;
    }

    /// Burn shares, receive tTokens.
    function unwrap(uint256 shares) external returns (uint256 tTokens) {
        tTokens = previewUnwrap(shares);
        balanceOf[msg.sender] -= shares;
        totalSupply -= shares;
        tBalance[address(this)] -= tTokens;
        tBalance[msg.sender] += tTokens;
    }

    /// ERC-20 style tToken transfer.
    function transferTokens(address to, uint256 tTokens) external {
        tBalance[msg.sender] -= tTokens;
        tBalance[to] += tTokens;
    }

    /// Deposit underlying assets: the market mints tTokens to the wrapper, the caller gets shares.
    function deposit(uint256 assets) external returns (uint256 shares) {
        shares = previewDeposit(assets);
        assetBalance[msg.sender] -= assets;
        tBalance[address(this)] += assets * SCALE / rate;
        balanceOf[msg.sender] += shares;
        totalSupply += shares;
    }

    /// Burn shares: the market redeems the tTokens, the caller gets underlying assets.
    function redeem(uint256 shares) external returns (uint256 assets) {
        uint256 tTokens = previewUnwrap(shares);
        balanceOf[msg.sender] -= shares;
        totalSupply -= shares;
        tBalance[address(this)] -= tTokens;
        assets = tTokens * rate / SCALE;
        assetBalance[msg.sender] += assets;
    }
}
