<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

**Cobra is a Python-like language for DeFi on the EVM.** Send a script as text and get the result in one Ethereum call. Both the compiler and interpreter are smart contracts written in [Fe](https://github.com/argotorg/fe). Once deployed, anyone can [run a script over RPC](docs/rpc.md) without installing a compiler. Scripts can inspect markets, calculate, and save caller-specific values. An optional [trader contract](docs/defi.md#trade-policies) executes Uniswap V2 swaps after a Cobra policy approves the order.

**[Try the live playground](https://cobra-live-playground.urbansnapdragon1.chatgpt.site)** · [Playground guide](docs/playground.md) · [Start here](docs/quickstart.md) · [Language](docs/language.md) · [DeFi](docs/defi.md) · [Examples](docs/examples.md) · [All docs](docs/README.md)

## Trade WETH for DAI with a Cobra policy

The owner sends a swap transaction to `CobraTrader`. It quotes the V2 pair, runs this precompiled Cobra policy, then transfers WETH into the pair and sends DAI back to the owner. The policy checks the deadline, balance, approval and minimum output before funds move.

```python
# The trader supplies these values. The caller sets the hard minimum.
owner, token_in, via, token_out, amount, quote, minimum, deadline = msg.args
assert block.timestamp <= deadline <= block.timestamp + 10 minutes
assert erc20.balance_of(token_in, owner) >= amount
assert erc20.approved(token_in, owner, msg.sender, amount)
assert quote >= minimum
minimum
```

The [fork test](tests/mainnet.py) wraps and approves WETH, then executes this transaction in an Ethereum fork simulation. Here `basic` is the compiled [policy](examples/trade_policy.cobra); `swap` encodes the trader's ABI call.

```py
basic = compile_example("trade_policy")
amount = 10**17  # 0.1 WETH
calls = [
    tx(WETH, selector("deposit()"), 2*amount),
    tx(WETH, selector("approve(address,uint256)") + words(trader, 2*amount)),
    swap(0, DAI, 140*10**18, timestamp+300, amount, basic),
]
rows = run(calls)
```

At Ethereum block **26,697,252**, the simulated swap received **152.609131040587207659 DAI**, above the owner's 140 DAI minimum. The test also checks a two-hop swap and a price-feed policy that rejects a large trade. [Run the fork simulation](docs/defi.md#fork-measurements) or [read the oracle policy](examples/oracle_policy.cobra). No mainnet transaction is sent.

## Record an ETH price high

```python
# ETH/USD on Ethereum, in basis points below my saved high.
assert chain.id == 1
price, updated = chainlink.latest(0x5f4ec3df9cbd43714fe2740f5e3616155c5b8419)
assert price > 0 and 0 < updated <= block.timestamp
assert block.timestamp - updated <= 1 hour

state.eth_high = max(state.eth_high, price)
price_impact(state.eth_high, price)
```

[Preview the drawdown](docs/contracts.md#track-a-personal-high) in basis points or commit a new high for your account. A commit writes `state.eth_high` for that caller; a preview discards the write. The [script](examples/eth_drawdown.cobra) rejects prices more than an hour old. It only samples prices when you call it.

**Status** · Experimental and unaudited. No public contract deployment yet. The [browser playground](docs/playground.md#read-ethereum-now) reads Ethereum state with an RPC simulation. [Run locally](docs/development.md) or see [how to call a deployed interpreter](docs/rpc.md).

[Apache 2.0](LICENSE) · [Artwork](assets/README.md)
