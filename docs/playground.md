[Cobra](../README.md) / [Documentation](README.md)

# Cobra Script Runner

The [Script Runner](https://g-r-a-n-t.github.io/cobra/) reads Ethereum state, builds unsigned calls and compiles executor calldata. It never signs or broadcasts transactions. A [local build](#build-the-file) runs from `cobra-script-runner.html`.

**Examples** opens editable scripts. **Documentation** searches guides and source code. The `#` beside a heading links to that section. Switching pages preserves the editor, arguments and output until reload.

## Compare WETH quotes

1. Open **WETH quotes** to price 1 WETH in USDC on Uniswap V2 and SushiSwap.
2. Press **Run** or Ctrl+Enter (⌘+Enter on Mac). Expand **Ethereum mainnet** below the result for the block hash.
3. To isolate the effect of trade size, enter the displayed block number under **Ethereum**, change `amount` to `10 ether` and run again. Divide each output by 10 to compare the price per WETH.

The [quote script](../examples/live_quotes.cobra) assumes USDC is token 0, WETH is token 1 and both pairs charge 0.30%. It models a single swap in each pool before gas. A quote does not guarantee execution.

| Example | Operation |
| --- | --- |
| [USDC supply](../examples/live_usdc.cobra) | Read the supply and block number |
| [V3 tick spacing](../examples/live_pool_tick_spacing.cobra) | Encode a selector, call the pool and decode a signed integer |
| [USDC in V3 pools](../examples/live_usdc_v3_pools.cobra) | Sum balances for the pairs and fee tiers listed in the script |
| [Vault migration](../examples/move_vault.cobra) | Compile [executor calldata](transactions.md) locally |

## Output formats

| Format | Output |
| --- | --- |
| Value | Run a read-only script and display its last expression |
| Call | Evaluate a [call builder](modes.md#call-builder) and export JSON with `to`, `value` and `data` |
| Transaction | Add the chain ID to the fixed call for a [signing wallet](modes.md#transaction-builder) |
| Executor calldata | Compile the script and inputs locally into `CobraExecutor.execute(bytes,int256[])` calldata. The executor evaluates the program later. |

[ETH drawdown](../examples/eth_drawdown.cobra) takes no arguments. **Compile** produces a call to the executor. The stored high changes only on successful execution. The [V3 swap](../examples/v3_multihop_trade.cobra) takes ten arguments, encodes a route and verifies the recipient’s balance increase.

Value, Call and Transaction reject `raw_call` and `state.*`. Executor calldata can include both. Compilation does not execute the script.

## Data sources

**Ethereum** sets the provider, caller and block. The default provider is [PublicNode](https://ethereum-rpc.publicnode.com/). A wallet provider or custom HTTPS endpoint must support `eth_call` state overrides and block-hash selection.

The provider receives the source and arguments. The runner installs the compiler and interpreter as temporary code for the simulation. The optional caller sets `msg.sender` without granting signing authority. A blank block selects the latest block. The runner pins the call to its hash.

**Local sample EVM** resets the sample accounts and contracts before each run. **Local sample contracts** lists their balances, prices and supported methods.

## Share a script

**Share** copies a URL whose fragment contains the source, inputs, output format, execution environment, caller and optional block. It excludes the RPC URL and wallet. Anyone with the link can read its contents. Opening an Ethereum link runs the script through PublicNode. Links from a local build open the hosted version, which may differ.

**Create tiny link** sends the full URL to is.gd. To keep a script local, select **… → Download script**.

## Inspect an account

**Examples → Inspect an account** defaults to `0x1001`, a local token contract with no ETH. Set **Arguments** to `0xcafe` to inspect the local caller with 3 ETH and no code. Changing only the arguments leaves the compiled image unchanged.

## Preview an unsigned call

Choose **Examples → Build a transfer** and press **Run**. Switch between **Transaction** and **Call** to compare the payloads. The script ends in `(to, value_wei, calldata)`. Use **Copy exact result** or **Save JSON** to export the proposal. The example is for local chain 31337.

**Call plan preview** compares direct and two-hop routes on fixed local pools. It shows the quote, price impact estimate and router calldata. To use a builder, replace the final dictionary with `(router, 0, calldata)`. Review the [router and pool assumptions](examples.md#preview-an-unsigned-call).

## Write a script

Select **Examples → Scratchpad** and **Local sample EVM**. Enter `12, 19, 16` under **Arguments**.

```python
values = msg.args
assert len(values) > 0
sum(values) // len(values)
```

The result is `15`. An empty argument list fails the assertion. Select the reported location to jump to the failing line. The runner accepts up to 64 comma-separated signed integers or hexadecimal addresses.

The output view wraps long results. **Copy exact result** preserves the original text.

## Runtime and gas

A worker runs `CobraCompiler` and `CobraShared` in [EthereumJS](https://github.com/ethereumjs/ethereumjs-monorepo) for local examples. It calls `assemble(bytes)` for the v1 image and source positions, then `executeReprWithArgs` or `buildCall` for the result. **Ethereum** calls `evalReprWithArgs` or `buildCallFromSource` through the selected RPC, pinned to a block hash. Both environments install the constructor’s output at the same simulated address. No storage overrides are required.

Local gas figures cover compilation and execution. [Transaction benchmarks](gas.md) include calldata and transaction overhead. Local calls time out after 15 seconds. RPC calls time out after 30 seconds and request up to 32 million gas. Providers may impose lower limits. [Language limits](errors.md#resource-limits) apply in both environments.

## Build the file

Use the [Fe toolchain](development.md), Node.js 22 or newer and npm. Run `make runner` from the repository root to build the contracts, install locked dependencies, run the [runner tests](../playground/test.mjs) and generate `out/cobra-script-runner.html`. The file bundles the compiler and shared interpreter. Packaging needs access to npm or a populated cache.

The file embeds fonts, artwork, licenses, both runtimes, guides and examples. Ethereum queries and external links require an internet connection.

## Publish on GitHub Pages

`make pages` stages `index.html` and `.nojekyll` in `out/pages/` for static hosting.
