[Cobra](../README.md) / [Documentation](README.md)

# Gas usage

For a read-only query, use [`eth_call`](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call). It costs no ETH in network fees and discards any writes. To save fields on-chain, send a transaction to `commit`.

The table shows **gas used by one simulated transaction per complete script**, including calldata and transaction overhead. Each column is an alternative way to run it once.

| Program | Send source | Send precompiled bytecode |
| --- | ---: | ---: |
| `bps(0.025 ether, 30)` | 68,023 | 34,060 |
| [Check an allowance](../examples/check_allowance.cobra) | 199,051 | 63,568 |
| [Check a swap and calculate minimum output](../examples/swap_check.cobra) | 333,755 | 93,981 |
| [Check a list of token balances](../examples/token_mask.cobra) | 350,499 | 152,811 |
| [Watch three tokens with runtime arguments](../examples/token_watch.cobra) | 651,373 | 390,590 |
| [Find the first funded token](../examples/first_funded.cobra) | 373,976 | 152,926 |
| [Compare routes at three gas prices](../examples/compare_routes.cobra) | 436,757 | 210,791 |
| [Read and format two token balances](../examples/portfolio.cobra) | 543,331 | 309,839 |
| [Split a payment and format three amounts](../examples/split.cobra) | 563,098 | 275,120 |
| [Compare two quotes after fees](../examples/net_quotes.cobra) | 723,411 | 282,539 |
| [Value a wallet and vault and read Aave](../examples/defi_portfolio.cobra) | 1,783,185 | 604,918 |
| [Quote a Uniswap V2 pair](../examples/pool_quote.cobra) | 646,082 | 173,848 |
| `sum(range(100))` | 639,681 | 595,233 |

**Source** runs the compiler and interpreter in one call. **Bytecode** skips the on-chain compiler. Request the image once through `compile` or build it locally, then send it with each call. The route, portfolio, split, quote and watchlist examples include the cost of formatting the result with the `Repr` methods. Watchlist costs include the owner and three token addresses in calldata. None of these scripts execute a trade.

Precompiling the swap check saves about 72% of its gas. For `sum(range(100))` it saves about 7% because the interpreter still has to run all 100 iterations.

**The first check-in** used 102,085 gas to write two new fields. The next successful check-in 24 hours later used 67,885 gas because both fields already held nonzero values. At an [effective gas price](https://ethereum.org/developers/docs/gas/) of 1 gwei, the first check-in would cost 0.000102085 ETH.

**Deploying the core contracts** used **10,332,137 gas** in total. That covers `CobraCompiler` (5,134,663) and `Cobra` (5,197,474). These measurements apply to the current core contracts. The planned [shared interpreter](modes.md#shared-interpreter) has no deployment measurement yet. The optional `CobraVaultAdapter` and `CobraTrader` cost 165,550 and 832,074 gas respectively to deploy in separate simulations.

The instruction budget bounds the number of VM instructions, but operations on large dictionaries can still be costly. In a separate local probe with a 30-million-gas call limit, equality of two 200-entry dictionaries used about 20.7 million gas. The same script with 225 entries used about 25.7 million gas, and 250 entries ran out of gas. A single 300-entry dictionary built successfully with about 13.2 million gas. These figures include the transaction overhead reported by Anvil. Run `make costs` to reproduce them, and choose a gas limit suitable for the chain and workload before sending a transaction.

Reproduce the measurements with `make compare`. These runs used Fe 26.7.0 at `38e20cfba` and Anvil 1.7.1 on Osaka. The Makefile builds the four EVM contracts with `-O s` and the native CLI with `-O 2`. [The harness](../tests/evm.py) uses local token and market fixtures with fixed replies. Actual costs vary with the contracts, input, state and execution path. [Fork measurements](defi.md#fork-measurements) include the swaps themselves.

See [the contract methods](contracts.md) for the differences between compiling, evaluating and replaying a script.
