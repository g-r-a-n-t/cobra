[Cobra](../README.md) / [Documentation](README.md)

# Browser playground

Open the [GitHub Pages playground](https://g-r-a-n-t.github.io/cobra/) or `cobra-playground.html` in a browser. The page includes the Cobra compiler, interpreter, editor and sample contracts. Local examples run offline without a wallet, RPC endpoint or local Fe installation. **Live Ethereum** reads real mainnet state through an RPC endpoint. If you have the repository instead of the HTML file, [build it once](#build-the-file).

This is the [read-only execution mode](modes.md#available-today). A live run returns an answer and cannot persist Cobra fields or make `raw_call` actions. The current reader does accept `state.name` syntax, but those fields start at zero on each call and are not saved.

## Read Ethereum now

Choose **USDC supply now** in the Live Ethereum group. The playground runs the source against the latest Ethereum block and shows the block number, hash and current USDC total supply. Run it again to see a newer block. The default RPC is [PublicNode](https://ethereum-rpc.publicnode.com/); you can choose a browser wallet provider or supply a custom HTTPS RPC in **Execution**. The provider must support `eth_call` state overrides and block-hash selection. Some wallet RPCs do not.

Choose **V3 pool raw read** to see `abi.selector`, `raw_staticcall` and `abi.int` read a method outside Cobra's built-in protocol helpers. Live mode uses the public read-only `CobraReader`; `raw_call` remains available only through an owner-controlled executor.

Choose **USDC in V3 pools** to sum USDC held by 16 selected V3 pools at one block. The output lists each pair and fee tier; it does not enumerate every pool on Ethereum.

The playground sends your source and arguments to the selected RPC in an `eth_call`. It inserts the bundled Cobra reader and compiler runtimes as temporary code for that call; no Cobra deployment, gas payment, signature or transaction is needed. A custom caller address changes `msg.sender` for the simulation; it does not give the script that account's signing authority. Enter a decimal block number to pin a read, or leave it blank for the latest block. The call uses the selected block's hash so its displayed hash identifies the state used, even if a reorganization occurs between the block lookup and the call.

**Copy share link** puts the script, arguments, mode, caller and optional block number in the URL fragment. GitHub Pages hosts the playground; the script stays in the link and does not require a GitHub file or account. The RPC URL and wallet are excluded. From a downloaded HTML file, the link points to the [hosted playground](https://g-r-a-n-t.github.io/cobra/) so another person can open it; a newer local build may support features the hosted version does not yet have. Use **Copy code** or **Download script** to share an exact local-only program. A recipient opening a live link uses PublicNode by default and can select another endpoint. **Create tiny link** opens is.gd with the hosted URL ready to shorten. Anyone with a shared link can read its source and arguments. Shortening a link sends its contents to is.gd. Use a trusted RPC for private scripts; the selected RPC receives their contents when you run them.

**EF tracked holdings** reads five attributed wallets and their identified lending and vault claims, then returns one formatted USD total. With empty Arguments it includes only execution-layer gross value. To include the 34 tracked validators, supply their total beacon balance in wei. The [valuation guide](ef-holdings.md) has a runner that fetches those balances, chooses the matching finalized execution block and prints the total alone.

## Change a quote

1. The playground opens with **Swap quote**. A local pool holds 1,000 WETH and 2,500,000 USDC. Swapping 1 WETH would return 2,490.017452 USDC in this example.
2. Change **Arguments** from `50` to `100`. Choose **Run**, or press Ctrl+Enter or ⌘+Enter. The quote stays the same. The minimum drops from 2,477.567365 to 2,465.117278 USDC because the allowed loss doubles from 0.5% to 1%.
3. Change `amount = 1 ether` to `amount = 10 ether` and run again. The output grows by less than ten times because of the pool's pricing formula.
4. Choose **Bytecode** to inspect or download the compiled `.cob` image. Changing only the arguments leaves the image unchanged.

The sample prices and balances are fixed. No trade takes place. **Local EVM** lists the sample contracts and block settings. The sample tokens return the same balances and allowances for every account.

## Write a script

Choose **Scratchpad** in the examples menu. Enter `2000, 50` in **Arguments** and run this script.

```python
quote, tolerance = msg.args
assert 0 <= tolerance <= 10_000
min_out(quote, tolerance)
```

The last expression returns `1990`. Try `2000, -1` and follow the error location back to the assertion. Arguments accept up to 64 comma-separated signed integers or hexadecimal addresses. Use raw units.

Each run starts with fresh state. Edits survive switching examples in the open page. Download your source or copy a share link to keep it across a reload. The output view adds line breaks to long results, and the copy button preserves Cobra’s exact return text.

## What runs

A worker runs the two Fe contracts in [EthereumJS](https://github.com/ethereumjs/ethereumjs-monorepo) for local examples. It calls `assemble(bytes)` to get the v1 image and the source position for each instruction, then `executeReprWithArgs(bytes,int256[])` to evaluate the image. The editor uses the source positions to highlight failures. Live mode calls `evalReprWithArgs(bytes,int256[])` through the selected RPC, with temporary code overrides for both contracts. It pins the call to the selected block hash.

The displayed gas covers the two local EVM calls. The figures exclude deployment and transaction overhead. They differ from the [transaction benchmarks](gas.md), which measure the public methods including calldata. Local calls stop after 15 seconds. Live RPC calls stop after 30 seconds and request up to 32 million gas from the node; providers may impose lower limits. Cobra’s [language limits](errors.md#resource-limits) also apply.

## Build the file

Use the [Fe toolchain](development.md), Node.js 22 or newer and npm. From the repository root run `make playground`. This builds the compiler, core interpreter and read-only reader, installs locked dependencies inside `playground/`, runs the [playground tests](../playground/test.mjs) and generates `out/cobra-playground.html`. Packaging needs access to npm or a populated cache.

You can copy the single HTML file to another machine or serve it as a static page. Fonts, artwork, licenses and both runtimes are embedded. The bundled editor keeps scripts in memory. Live reads and external documentation links need internet access.

## Publish on GitHub Pages

Run `make pages` to build and test the playground and place `index.html` and `.nojekyll` in `out/pages/`. Publish those two files from the root of this repository's `gh-pages` branch, with **Settings → Pages → Deploy from a branch → gh-pages / (root)**. A pushed page opens at `https://g-r-a-n-t.github.io/cobra/`. The script is encoded in the share link's fragment, so publishing a new page never requires uploading individual scripts.
