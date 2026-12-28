[Cobra](../README.md)

# Cobra documentation

Start with the [five execution modes](modes.md). Four are designed to share one stateless interpreter. Deploy your own for saved fields or a dedicated account. The [playground](playground.md) lets you try live reads and preview calldata today.

**[Try a first script](quickstart.md)** · [Use the live playground](playground.md) · [Browse examples](examples.md) · [Read the language reference](language.md)

## Choose a guide

| Goal | Guide |
| --- | --- |
| Learn the syntax and built-ins | [Language](language.md) |
| Read accounts, tokens and EVM context | [Ethereum](ethereum.md) |
| Make read-only RPC calls or share a script | [Playground](playground.md) and [RPC walkthrough](rpc.md) |
| Preview a transaction for a signer or a call for a contract | [Builder example](examples.md#preview-an-unsigned-call) |
| Understand how a script could act as an existing contract | [Delegatecall design](modes.md#delegatecall) |
| Save caller-scoped integer fields | [Contract interface](contracts.md#saved-fields) |
| Build ABI bytes or call another contract | [Raw calls](raw-calls.md) |
| Explore vaults, feeds and trading examples | [DeFi](defi.md) and [examples](examples.md) |

There is no public Cobra deployment yet. The hosted playground reads Ethereum through temporary code in an RPC simulation. A native CLI and EVM contracts are available for local development. All contracts are experimental and unaudited.

## Reference and development

- [Available today](modes.md#available-today) maps each mode to the contracts and examples you can use now.
- [Contract interface](contracts.md) lists source, bytecode, argument and result methods.
- [Errors and limits](errors.md) lists error codes and resource bounds.
- [Gas measurements](gas.md) compares complete source and bytecode executions.
- [Local development](development.md) covers builds, tests and the Fe workspace.
