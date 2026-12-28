[Cobra](../README.md)

# Cobra documentation

Cobra scripts calculate and return results. The language stays the same across the local CLI and EVM hosts; the host decides whether a script may read chain state, save fields or call another contract. Start with [execution modes](modes.md) to choose the right authority boundary.

**[Try a first script](quickstart.md)** · [Use the live playground](playground.md) · [Browse examples](examples.md) · [Read the language reference](language.md)

## Choose a guide

| Goal | Guide |
| --- | --- |
| Learn the syntax and built-ins | [Language](language.md) |
| Read accounts, tokens and EVM context | [Ethereum](ethereum.md) |
| Make read-only RPC calls or share a script | [Playground](playground.md) and [RPC walkthrough](rpc.md) |
| Save caller-scoped integer fields | [Contract interface](contracts.md#saved-fields) |
| Build ABI bytes or call another contract | [Raw calls](raw-calls.md) |
| Explore vaults, feeds and trading examples | [DeFi](defi.md) and [examples](examples.md) |

There is no public Cobra deployment yet. The hosted playground reads Ethereum through temporary code in an RPC simulation. A native CLI and EVM contracts are available for local development. All contracts are experimental and unaudited.

## Reference and development

- [Execution modes](modes.md) separates results from authority and describes current and proposed hosts.
- [Contract interface](contracts.md) lists source, bytecode, argument and result methods.
- [Errors and limits](errors.md) lists error codes and resource bounds.
- [Gas measurements](gas.md) compares complete source and bytecode executions.
- [Local development](development.md) covers builds, tests and the Fe workspace.
- [EF holdings tool](ef-holdings.md) documents a specialized read-only valuation runner outside the example set.
