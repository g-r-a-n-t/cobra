<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

**Cobra is a Python-like language for DeFi on the EVM.** Send a script as text and get the result in one Ethereum call. Both the compiler and interpreter are smart contracts written in [Fe](https://github.com/argotorg/fe). Once deployed, anyone can [run a script over RPC](docs/rpc.md) without installing a compiler.

**[Playground](docs/playground.md)** · [Start here](docs/quickstart.md) · [Language](docs/language.md) · [DeFi](docs/defi.md) · [Examples](docs/examples.md) · [All docs](docs/README.md)

## How much WETH could these vault shares buy?

Read the owner's redemption limit, preview the DAI proceeds and quote a swap against the pool's reserves.

```python
# Ethereum mainnet, sDAI shares to DAI to WETH.
owner = 0x4c612e3b15b96ff9a6faed838f8d07d479a8dd4c
vault = 0x83f20f44975d03b1b09e64809b757c47f942beea
pair = 0xa478c2975ab1ea89e8196811f51a7b7ade33eb11

assert chain.id == 1 and erc4626.asset(vault) == uniswap_v2.token0(pair)
shares = erc4626.max_redeem(vault, owner)
dai = erc4626.preview_redeem(vault, shares) if shares else 0
x, y, _ = uniswap_v2.reserves(pair)
weth = uniswap_v2.quote(dai, x, y) if dai else 0
format_units(weth, 18)
```

At Ethereum block **26,697,252** the [script](examples/vault_to_weth.cobra) returned **32.496511905696160367 WETH**. This is a quote before gas. [Reproduce it on a local fork](docs/quickstart.md#read-a-real-vault) or [compare two routes](docs/examples.md#compare-live-pools).

## How far has ETH fallen from my recorded high?

```python
# ETH/USD on Ethereum, in basis points below my saved high.
assert chain.id == 1
price, updated = chainlink.latest(0x5f4ec3df9cbd43714fe2740f5e3616155c5b8419)
assert price > 0 and 0 < updated <= block.timestamp
assert block.timestamp - updated <= 1 hour

state.eth_high = max(state.eth_high, price)
price_impact(state.eth_high, price)
```

[Preview the drawdown](docs/contracts.md#track-a-personal-high) in basis points or commit a new high for your account. The [script](examples/eth_drawdown.cobra) rejects prices more than an hour old. It only samples prices when you call it.

**Status** · Experimental and unaudited. No public deployment yet. [Run locally](docs/development.md) or see [how to call a deployed interpreter](docs/rpc.md).

[Apache 2.0](LICENSE) · [Artwork](assets/README.md)
