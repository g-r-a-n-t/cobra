[Cobra](../README.md) / [Documentation](README.md)

# Offline playground

Open `cobra-playground.html` in a browser. The file includes the Cobra compiler, interpreter, editor and sample contracts. You can run it offline without a wallet, RPC endpoint or local Fe installation. If you have the repository instead of the HTML file, [build it once](#build-the-file).

## Change a quote

1. The playground opens with **Swap quote**. A local pool holds 1,000 WETH and 2,500,000 USDC. Swapping 1 WETH would return 2,490.017452 USDC in this example.
2. Change **Arguments** from `50` to `100`. Choose **Run**, or press Ctrl+Enter or ⌘+Enter. The quote stays the same. The minimum drops from 2,477.567365 to 2,465.117278 USDC because the allowed loss doubles from 0.5% to 1%.
3. Change `amount = 1 ether` to `amount = 10 ether` and run again. The output grows by less than ten times because of the pool's pricing formula.
4. Choose **Bytecode** to inspect or download the compiled `.cob` image. Changing only the arguments leaves the image unchanged.

The sample prices and balances are fixed. No trade takes place. **Local EVM** lists the sample contracts and block settings. The sample tokens return the same balances and allowances for every account. For historical Ethereum data, use the [fork walkthrough](quickstart.md#read-a-real-vault).

## Write a script

Choose **Scratchpad** in the examples menu. Enter `2000, 50` in **Arguments** and run this script.

```python
quote, tolerance = msg.args
assert 0 <= tolerance <= 10_000
min_out(quote, tolerance)
```

The last expression returns `1990`. Try `2000, -1` and follow the error location back to the assertion. Arguments accept up to 64 comma-separated signed integers or hexadecimal addresses. Use raw units.

Each run starts with fresh state. Edits survive switching examples in the open page. Download your source to keep it across a reload. The output view adds line breaks to long results, and the copy button preserves Cobra’s exact return text.

## What runs

A worker runs the two Fe contracts in [EthereumJS](https://github.com/ethereumjs/ethereumjs-monorepo). It calls `assemble(bytes)` to get the v1 image and the source position for each instruction, then `executeReprWithArgs(bytes,int256[])` to evaluate the image. The editor uses the source positions to highlight failures.

Gas covers those two local EVM calls. The figures exclude deployment and transaction overhead. They differ from the [transaction benchmarks](gas.md), which measure the public methods including calldata. The playground caps each call at 16 million gas and stops a run after 15 seconds. Cobra’s [language limits](errors.md#resource-limits) also apply.

## Build the file

Use the [Fe toolchain](development.md), Node.js 22 or newer and npm. From the repository root run `make playground`. This builds the two contracts, installs locked dependencies inside `playground/`, runs the [playground tests](../playground/test.mjs) and generates `out/cobra-playground.html`. Packaging needs access to npm or a populated cache.

You can copy the single HTML file to another machine or serve it as a static page. Fonts, artwork, licenses and both runtimes are embedded. The bundled editor keeps scripts in memory. External documentation links need internet access.
