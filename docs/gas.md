[Cobra](../README.md) / [Documentation](README.md)

# Gas usage

For a read-only query, use [`eth_call`](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call). It costs no ETH in network fees and discards any writes. To save fields on-chain, send a transaction to `commit`.

The table shows **gas used by one simulated transaction per complete script**, including calldata and transaction overhead. Each column is an alternative way to run it once.

| Program | Send source | Send precompiled bytecode |
| --- | ---: | ---: |
| `bps(0.025 ether, 30)` | 71,933 | 33,784 |
| [Check an allowance](../examples/check_allowance.cobra) | 219,573 | 63,303 |
| [Check a swap and calculate minimum output](../examples/swap_check.cobra) | 374,671 | 93,248 |
| [Check a list of token balances](../examples/token_mask.cobra) | 375,364 | 151,605 |
| [Watch three tokens with runtime arguments](../examples/token_watch.cobra) | 692,618 | 393,983 |
| [Find the first funded token](../examples/first_funded.cobra) | 405,891 | 153,502 |
| [Compare routes at three gas prices](../examples/compare_routes.cobra) | 458,910 | 204,331 |
| [Read and format two token balances](../examples/portfolio.cobra) | 580,913 | 313,897 |
| [Split a payment and format three amounts](../examples/split.cobra) | 601,364 | 271,853 |
| [Compare two quotes after fees](../examples/net_quotes.cobra) | 784,977 | 281,945 |
| [Value a wallet and vault and read Aave](../examples/defi_portfolio.cobra) | 1,950,169 | 597,579 |
| [Quote a Uniswap V2 pair](../examples/pool_quote.cobra) | 728,045 | 174,938 |
| `sum(range(100))` | 638,093 | 589,781 |

**Source** runs the compiler and interpreter in one call. **Bytecode** skips the on-chain compiler. Request the image once through `compile` or build it locally, then send it with each call. The route, portfolio, split, quote and watchlist examples include the cost of formatting the result with the `Repr` methods. Watchlist costs include the owner and three token addresses in calldata. None of these scripts execute a trade.

Precompiling the swap check saves about 75% of its gas. For `sum(range(100))` it saves about 8% because the interpreter still has to run all 100 iterations.

**The first check-in** used 101,101 gas to write two new fields. The next successful check-in 24 hours later used 66,901 gas because both fields already held nonzero values. At an [effective gas price](https://ethereum.org/developers/docs/gas/) of 1 gwei, the first check-in would cost 0.000101101 ETH.

**Deploying the shared contracts** used **10,551,955 gas** in total. That covers `CobraCompiler` (5,213,286) and `Cobra` (5,338,669). All scripts and callers can reuse that pair. The optional `CobraVaultAdapter` and `CobraTrader` cost 165,550 and 832,074 gas respectively to deploy in separate simulations.

Reproduce the measurements with `make compare`. These runs used Fe 26.7.0 at `38e20cfba` and Anvil 1.7.1 on Osaka. The Makefile builds the four EVM contracts with `-O s` and the native CLI with `-O 2`. [The harness](../tests/evm.py) uses local token and market fixtures with fixed replies. Actual costs vary with the contracts, input, state and execution path. [Fork measurements](defi.md#fork-measurements) include the swaps themselves.

See [the contract methods](contracts.md) for the differences between compiling, evaluating and replaying a script.
