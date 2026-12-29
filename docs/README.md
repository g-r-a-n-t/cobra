[Cobra](../README.md)

# Cobra documentation

Cobra scripts run in a native CLI or an EVM interpreter. The [Script Runner](playground.md) supports Ethereum queries, call and transaction builders, and local compilation for `CobraExecutor`.

The [pool quote script](../examples/live_quotes.cobra) compares the USDC output for a WETH swap on two exchanges at the same block.

[Vault migration](transactions.md) uses the proceeds of a redemption to select a destination vault. If the deposit mints too few shares, the redemption and deposit both revert.

## Guides

| Goal | Guide |
| --- | --- |
| Write a script | [Quickstart](quickstart.md) and [examples](examples.md) |
| Choose an interpreter | [Execution modes](modes.md) and [programmable transactions](transactions.md) |
| Learn the syntax and built-ins | [Language](language.md) |
| Read accounts, tokens and EVM context | [Ethereum](ethereum.md) |
| Make read-only RPC calls or share a script | [Script Runner](playground.md) and [RPC walkthrough](rpc.md) |
| Build a transaction for a signer or a call for a contract | [Builder example](examples.md#preview-an-unsigned-call) |
| Run a script with an existing contract’s authority | [Delegatecall](modes.md#delegatecall) |
| Save caller-scoped integer fields | [Contract interface](contracts.md#saved-fields) |
| Build ABI bytes or call another contract | [Raw calls](raw-calls.md) |
| Explore vaults, feeds and trading examples | [DeFi](defi.md) and [examples](examples.md) |

The contracts are experimental and unaudited. There is no public deployment. Ethereum queries use temporary code in an RPC simulation.

## Reference and development

- [Permissions and risks by execution mode](modes.md#permissions-and-risks)
- [Contract methods and return types](contracts.md)
- [Error codes and resource limits](errors.md)
- [Gas measurements for source and bytecode](gas.md)
- [Builds, tests and the Fe workspace](development.md)
