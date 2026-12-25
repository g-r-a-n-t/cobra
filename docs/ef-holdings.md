[Cobra](../README.md) / [Documentation](README.md) / [Examples](examples.md)

# Track EF mainnet holdings

[ef_tracked_holdings.cobra](../examples/ef_tracked_holdings.cobra) values the five-wallet scope in the December 24 Feend treasury handoff. It includes EthDev, EF 1, EF 2, the EF DeFi Multisig and the separately attributed Grant Provider. It excludes FoundationTipJar. Those addresses are a tracked set, not a complete inventory of Foundation assets.

The script reads native ETH, WETH, stETH, three WETH lending receipt tokens, three WETH vault claims, direct USDC and DAI, and two USDC vault claims. It verifies each vault's underlying token. WETH and stETH count as one ETH per unit; USDC and DAI count as one dollar per unit. The ETH/USD price comes from the [Chainlink mainnet feed](https://data.chain.link/feeds/ethereum/mainnet/eth-usd), checked for an update within two hours of the selected block. Vault conversions are book values, not guaranteed redemption proceeds. The result is **gross tracked value**, before debts, fees or liquidity discounts.

## Run it in the browser

Choose **EF tracked holdings** in the [live playground](playground.md#read-ethereum-now). The script returns a single decimal USD total with eight fractional digits. Empty Arguments returns the execution-layer value only. The 34 validator balances live in beacon state, which the Cobra EVM interpreter cannot read directly. You may enter their total balance in **wei** as one Argument to include staking. A shared link preserves that input, so its staking component does not update when a recipient opens it later.

## Run the aligned snapshot

From a checkout with the [Fe toolchain](development.md), run `make evm reader` and then `node tools/ef_holdings.mjs`. The runner fetches a finalized beacon header, its block and the 34 identified validator balances at that header's state root. It validates their withdrawal credentials, converts gwei to wei, then runs the Cobra script at the block's execution payload number. It checks that the execution RPC returns the same block hash, then prints only the USD total.

The validator indices are the 34 found in the handoff; this runner does not discover newly added validators. The script excludes assets outside the handoff's comparable scope, including GHO, USDT, governance tokens, other liabilities, off-chain assets, other wallets and other chains. Wallet attribution and completeness require separate investigation.

At the handoff's execution block 26,704,731, the Cobra script reproduced its quantities: 93,785.110744938524121089 native ETH, 1,815.857016722381395824 WETH/stETH, 26,588.343975210270731460 ETH in lending claims, and $34,589,766.19503780 of included stablecoins at par. The script's USD result differs from the handoff's Coinbase-priced result because it uses the Chainlink answer from that block.
