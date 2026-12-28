[Cobra](../README.md) / [Documentation](README.md)

# Browser playground

Open the [GitHub Pages playground](https://g-r-a-n-t.github.io/cobra/) or `cobra-playground.html` in a browser. The page includes the Cobra compiler, interpreter, editor and sample contracts. Local examples run offline without a wallet, RPC endpoint or local Fe installation. **Live Ethereum** reads real mainnet state through an RPC endpoint. If you have the repository instead of the HTML file, [build it once](#build-the-file).

Open **Documentation** in the header to read the bundled guides and example sources. Search by topic, function name or code identifier; selecting a result opens the matching section. The search works offline.

This is the [read-only execution mode](modes.md#available-today). A live run returns an answer and cannot persist Cobra fields or make `raw_call` actions. The current reader does accept `state.name` syntax, but those fields start at zero on each call and are not saved.

## Read Ethereum now

Choose **USDC supply now** in the Live Ethereum group. The playground runs the source against the latest Ethereum block and shows the block number, hash and current USDC total supply. Run it again to see a newer block. The default RPC is [PublicNode](https://ethereum-rpc.publicnode.com/); you can choose a browser wallet provider or supply a custom HTTPS RPC in **Execution**. The provider must support `eth_call` state overrides and block-hash selection. Some wallet RPCs do not.

Choose **V3 pool raw read** to see `abi.selector`, `raw_staticcall` and `abi.int` read a method outside Cobra's built-in protocol helpers. Live mode uses the public read-only `CobraReader`; `raw_call` remains available only through an owner-controlled executor.

Choose **USDC in V3 pools** to sum USDC held by 16 selected V3 pools at one block. The output lists each pair and fee tier; it does not enumerate every pool on Ethereum.

The playground sends your source and arguments to the selected RPC in an `eth_call`. It inserts the bundled Cobra reader and compiler runtimes as temporary code for that call; no Cobra deployment, gas payment, signature or transaction is needed. A custom caller address changes `msg.sender` for the simulation; it does not give the script that account's signing authority. Enter a decimal block number to pin a read, or leave it blank for the latest block. The call uses the selected block's hash so its displayed hash identifies the state used, even if a reorganization occurs between the block lookup and the call.

**Copy share link** puts the script, arguments, mode, caller and optional block number in the URL fragment. GitHub Pages hosts the playground; the script stays in the link and does not require a GitHub file or account. The RPC URL and wallet are excluded. From a downloaded HTML file, the link points to the [hosted playground](https://g-r-a-n-t.github.io/cobra/) so another person can open it; a newer local build may support features the hosted version does not yet have. Use **Copy code** or **Download script** to share an exact local-only program. A recipient opening a live link uses PublicNode by default and can select another endpoint. **Create tiny link** opens is.gd with the hosted URL ready to shorten. Anyone with a shared link can read its source and arguments. Shortening a link sends its contents to is.gd. Use a trusted RPC for private scripts; the selected RPC receives their contents when you run them.

## Inspect an account

1. The playground opens with **Inspect an account** in Local EVM mode. Address `0x1001` is a sample token contract with code and no ETH.
2. Change **Arguments** to `0xcafe` and choose **Run**, or press Ctrl+Enter or ⌘+Enter. That local caller has 3 ETH and no contract code. The script only observes the address; it cannot spend its ETH.
3. Choose **Bytecode** to inspect or download the compiled `.cob` image. Changing only the argument leaves the image unchanged.

The local fixtures and block are fixed. **Local EVM** lists the sample accounts, tokens and pools. To read a real address, choose Live Ethereum and supply an address on that chain.

## Preview an unsigned call

Choose **Call plan preview** under Market analysis. It reads three local V2 pools, compares direct and two-hop outputs for one input, and returns a selected route, quote, price impact estimate, minimum output, router placeholder and ABI calldata. It neither signs nor sends a transaction. Cobra currently displays the calldata as escaped bytes; the [example guide](examples.md#preview-an-unsigned-call) explains the router and pool assumptions. The input amount and tolerance can change the plan while the source and bytecode stay the same.

## Write a script

Choose **Scratchpad** in the examples menu. Enter `12, 19, 16` in **Arguments** and run this script.

```python
values = msg.args
assert len(values) > 0
sum(values) // len(values)
```

The last expression returns `15`. Try empty Arguments and follow the error location back to the assertion. Arguments accept up to 64 comma-separated signed integers or hexadecimal addresses.

Each run starts with fresh state. Edits survive switching examples in the open page. Download your source or copy a share link to keep it across a reload. The output view adds line breaks to long results, and the copy button preserves Cobra’s exact return text.

## What runs

A worker runs the Fe compiler and read-only `CobraReader` in [EthereumJS](https://github.com/ethereumjs/ethereumjs-monorepo) for local examples. It calls `assemble(bytes)` to get the v1 image and the source position for each instruction, then `executeReprWithArgs(bytes,int256[])` to evaluate the image. The editor uses the source positions to highlight failures. Live mode calls `evalReprWithArgs(bytes,int256[])` through the selected RPC, with temporary code overrides for both contracts. It pins the call to the selected block hash.

The displayed gas covers the two local EVM calls. The figures exclude deployment and transaction overhead. They differ from the [transaction benchmarks](gas.md), which measure the public methods including calldata. Local calls stop after 15 seconds. Live RPC calls stop after 30 seconds and request up to 32 million gas from the node; providers may impose lower limits. Cobra’s [language limits](errors.md#resource-limits) also apply.

## Build the file

Use the [Fe toolchain](development.md), Node.js 22 or newer and npm. From the repository root run `make playground`. This builds the compiler, core interpreter and read-only reader, installs locked dependencies inside `playground/`, runs the [playground tests](../playground/test.mjs) and generates `out/cobra-playground.html`. The playground bundles the compiler and reader. Packaging needs access to npm or a populated cache.

You can copy the single HTML file to another machine or serve it as a static page. Fonts, artwork, licenses, both runtimes and the complete Cobra guides and example sources are embedded. Open **Documentation** in the header or examples menu to read them offline. The bundled editor keeps scripts in memory. Live reads and links to external sources need internet access.

## Publish on GitHub Pages

Run `make pages` to build and test the playground and place `index.html` and `.nojekyll` in `out/pages/`. Publish those two files from the root of this repository's `gh-pages` branch, with **Settings → Pages → Deploy from a branch → gh-pages / (root)**. A pushed page opens at `https://g-r-a-n-t.github.io/cobra/`. The script is encoded in the share link's fragment, so publishing a new page never requires uploading individual scripts.
