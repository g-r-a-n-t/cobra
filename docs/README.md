[Cobra](../README.md)

# Cobra documentation

Cobra runs small Python-like programs on the Ethereum Virtual Machine. A script can read several contracts at the same block, do exact integer arithmetic and return one answer. It can also save a few integers for its caller.

**[Write your first script](quickstart.md)** · [Browse examples](examples.md) · [Read the language reference](language.md)

## Choose how to run

| I want to… | Start with | What I need |
| --- | --- | --- |
| Run and edit examples offline | [Browser playground](playground.md) | A built HTML file and a browser |
| Read live mainnet state, including arbitrary ABI methods, and share a script | [Live playground](playground.md#read-ethereum-now) | A browser and an RPC that supports state overrides |
| Try syntax, formulas or functions | [Native shell](development.md#interactive-shell) | A local build of the CLI |
| Read a real vault or quote a swap today | [Ethereum fork](quickstart.md#read-a-real-vault) | Fe, Anvil, Python 3 and an RPC endpoint |
| Send source to an existing interpreter | [Call Cobra over RPC](rpc.md) | Its address and an RPC endpoint on the same chain |
| Save a value between calls | [Preview and commit](contracts.md#saved-fields) | Bytecode from `compile` and a transaction to persist it |
| Send arbitrary calldata from an owned contract | [Raw calls](raw-calls.md) | A deployed executor, compiled script and a transaction sender |
| Try the offline examples and fixtures | [Local tests](development.md#verification) | Fe, Python 3 and Anvil |

The project has no public contract deployment yet. The live playground uses temporary code in an RPC simulation. When an interpreter is deployed you can call it directly without installing Fe or building Cobra. The contracts are experimental and unaudited.

## Write a script

- [Language](language.md) covers values, arithmetic, control flow, comprehensions, functions and differences from Python.
- [Ethereum](ethereum.md) covers addresses, token and NFT balances, allowances, amounts and time.
- [DeFi](defi.md) covers vaults, feeds, Aave, Uniswap, rounding, adapters and the optional trade executor.
- [Raw calls](raw-calls.md) covers binary calldata, ABI helpers, the public reader and owner-controlled executor.
- [Examples](examples.md) pairs runnable programs with inputs, results and explanations.
- [EF tracked holdings](ef-holdings.md) explains a mainnet treasury valuation script and its beacon input.

## Integrate and troubleshoot

- [RPC walkthrough](rpc.md) shows exactly what goes over the wire, including a browser example.
- [Contract interface](contracts.md) describes source, bytecode, arguments, results and per-caller storage.
- [Errors and limits](errors.md) maps every error number to its cause and a way to diagnose it.
- [Gas measurements](gas.md) compares sending source and replaying bytecode for complete scripts.
- [Local development](development.md) covers the CLI, Fe workspace, bytecode format and tests.
