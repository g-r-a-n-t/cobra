[Cobra](../README.md) / [Documentation](README.md)

# Gas usage

[`eth_call`](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call) incurs no network fee. Submitting an exported request costs gas. A transaction that builds and executes a call pays for both operations. Delegated execution consumes gas in the host’s transaction. Persisting fields requires a transaction to `CobraExecutor.execute` or the core contract’s `commit`.

Each figure covers one simulated transaction on the core `Cobra` contract, including calldata and transaction overhead.

| Program | Send source | Send precompiled bytecode |
| --- | ---: | ---: |
| `bps(0.025 ether, 30)` | 69,135 | 34,257 |
| [Check an allowance](../examples/check_allowance.cobra) | 202,589 | 64,218 |
| [Check a swap and calculate minimum output](../examples/swap_check.cobra) | 340,748 | 95,340 |
| [Check a list of token balances](../examples/token_mask.cobra) | 362,475 | 156,232 |
| [Watch three tokens with runtime arguments](../examples/token_watch.cobra) | 668,338 | 396,166 |
| [Find the first funded token](../examples/first_funded.cobra) | 385,082 | 155,905 |
| [Compare routes at three gas prices](../examples/compare_routes.cobra) | 453,855 | 215,065 |
| [Read and format two token balances](../examples/portfolio.cobra) | 556,491 | 313,084 |
| [Split a payment and format three amounts](../examples/split.cobra) | 583,044 | 280,986 |
| [Compare two quotes after fees](../examples/net_quotes.cobra) | 743,700 | 287,259 |
| [Value a wallet and vault and read Aave](../examples/defi_portfolio.cobra) | 1,809,771 | 612,092 |
| [Quote a Uniswap V2 pair](../examples/pool_quote.cobra) | 662,224 | 177,003 |
| `sum(range(100))` | 663,796 | 616,653 |

**Source** runs the compiler and interpreter in one call. **Bytecode** skips the on-chain compiler. Request the image once through `compile` or build it locally, then send it with each call. The route, portfolio, split, quote and watchlist examples include the cost of formatting the result with the `Repr` methods. Watchlist costs include the owner and three token addresses in calldata. None of these scripts execute a trade.

Precompiling the swap check saves about 72% of its gas. For `sum(range(100))` it saves about 7% because the interpreter still has to run all 100 iterations.

**The first check-in** used 102,688 gas to write two new fields. The next successful check-in 24 hours later used 68,488 gas because both fields already held nonzero values. At an [effective gas price](https://ethereum.org/developers/docs/gas/) of 1 gwei, the first check-in would cost 0.000102688 ETH.

**Deployment** depends on the execution mode. The [shared interpreter](modes.md#shared-interpreter) and its compiler together used 10,555,552 gas. The [owned executor](modes.md#owned-interpreter) accepts precompiled images and can be deployed on its own.

| Contract | Deployment gas |
| --- | ---: |
| `CobraCompiler` | 5,309,464 |
| `CobraShared` | 5,246,088 |
| `CobraExecutor` | 5,076,043 |
| `Cobra` | 5,316,592 |
| `CobraVaultAdapter` | 165,550 |
| `CobraTrader` | 832,074 |

The instruction budget bounds the number of VM instructions, but operations on large dictionaries can still be costly. In a separate local probe with a 30-million-gas call limit, equality of two 200-entry dictionaries used about 20.7 million gas. The same script with 225 entries used about 25.7 million gas, and 250 entries ran out of gas. A single 300-entry dictionary built successfully with about 13.2 million gas. These figures include the transaction overhead reported by Anvil. Run `make costs` to reproduce them, and choose a gas limit suitable for the chain and workload before sending a transaction.

Reproduce the tables with `make compare`. These runs used Fe 26.7.0 at `11b586032` and Anvil 1.7.1 on Osaka. The Makefile builds EVM contracts with `-O s` and the native CLI with `-O 2`. The [core harness](../tests/evm.py) uses local token and market fixtures with fixed replies. The [mode tests](../tests/modes.py) measure the two additional deployments. Actual costs vary with the contracts, input, state and execution path. [Fork measurements](defi.md#fork-measurements) include the swaps themselves.

[Contract methods for compilation, evaluation and replay](contracts.md).
