<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

**Cobra is a Python-like language for DeFi on the EVM.** Send a script as text and get the result in one Ethereum call. Both the compiler and interpreter are smart contracts written in [Fe](https://github.com/argotorg/fe). Once deployed, anyone can [run a script over RPC](docs/rpc.md) without installing a compiler. Scripts can inspect markets, calculate, and save caller-specific values. The live reader supports arbitrary read-only contract calls with ABI calldata. Optional owner-controlled contracts can [trade](docs/defi.md#trade-policies) or [send raw calls](docs/raw-calls.md).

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

## Call a token with raw calldata

An owner-controlled [CobraExecutor](docs/raw-calls.md) can execute a script that builds ABI calldata, calls any contract, and checks its raw reply. The target sees the executor as `msg.sender`. This example transfers tokens already held by the executor.

```python
# Run through an owner-controlled CobraExecutor holding a standard ERC-20.
token, recipient, amount = msg.args
balance = abi.selector('balanceOf(address)') + abi.word(self.address)
ok, before_data = raw_staticcall(token, balance)
assert ok
before = abi.uint(before_data, 0)
assert 0 < amount <= before

transfer = abi.selector('transfer(address,uint256)') + abi.word(recipient) + abi.word(amount)
ok, result = raw_call(token, transfer)
assert ok and abi.uint(result, 0) == 1

ok, after_data = raw_staticcall(token, balance)
assert ok and abi.uint(after_data, 0) + amount == before
amount
```

The [script](examples/raw_transfer.cobra) runs in the local EVM test against a funded token mock. It uses a zero-value call, checks the ERC-20 boolean reply and verifies the executor's debit. For caller-specific storage, see the [ETH price high](docs/contracts.md#track-a-personal-high) example.

**Status** · Experimental and unaudited. No public contract deployment yet. The [browser playground](docs/playground.md#read-ethereum-now) reads Ethereum state with an RPC simulation. [Run locally](docs/development.md) or see [how to call a deployed interpreter](docs/rpc.md).

[Apache 2.0](LICENSE) · [Artwork](assets/README.md)
