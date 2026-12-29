<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

**Cobra is a Python-like scripting language for Ethereum.** A transaction can carry a program in calldata. The interpreter runs it on the EVM, where the result of one contract call can determine the next.

**[Open the Script Runner](https://g-r-a-n-t.github.io/cobra/)** · [Examples](docs/examples.md) · [Documentation](docs/README.md)

## Vault migration

The [vault migration script](examples/move_vault.cobra) redeems shares, measures the proceeds and checks the preferred vault’s remaining capacity. If the proceeds exceed that limit, the script selects a backup vault.

```cobra
capacity = erc4626.max_deposit(preferred, owner)
use_preferred = capacity == -1 or capacity >= received
vault = preferred if use_preferred else backup
minimum = min_preferred if use_preferred else min_backup
```

After the deposit, the script checks how many shares the executor received. If the amount falls below the minimum for that vault, the transaction reverts, including the redemption. [Vault routing and rollback](docs/transactions.md#vault-routing-and-rollback) covers the tests.

## WETH quotes

The Script Runner opens with a [comparison of Uniswap and SushiSwap quotes](examples/live_quotes.cobra). Press **Run** to price 1 WETH in USDC on both exchanges at the same block.

## Execution modes

`CobraShared` has no persistent or transient storage. `CobraExecutor` provides a dedicated address and persistent fields for one owner.

| Mode | Interpreter | Operation |
| --- | --- | --- |
| [Read-only](docs/modes.md#read-only) | Shared | Query Ethereum and return a result. |
| [Transaction builder](docs/modes.md#transaction-builder) | Shared | Prepare a transaction for a wallet to sign. |
| [Call builder](docs/modes.md#call-builder) | Shared | Prepare a call for a contract to check and execute. |
| [Delegatecall](docs/modes.md#delegatecall) | Shared | Run a script as an existing contract, using its assets and permissions. |
| [Owned interpreter](docs/modes.md#owned-interpreter) | Your own | Save fields across calls or act from a dedicated address. |

The [Script Runner](docs/playground.md) reads Ethereum, exports calls and unsigned transactions, and compiles executor calldata. Signing and broadcasting happen outside the runner. [Swap execution by mode](docs/modes.md#swap-execution-by-mode).

## Language

The compiler and bounded runtime are written in [Fe](https://github.com/argotorg/fe). Single-file scripts support checked signed 256-bit integers, immutable collections, functions and control flow. The native CLI and EVM interpreter run the same versioned Cobra bytecode.

**[Quickstart](docs/quickstart.md)** · [Language](docs/language.md) · [Examples](docs/examples.md) · [Ethereum](docs/ethereum.md) · [DeFi](docs/defi.md) · [All docs](docs/README.md)

The contracts are experimental and unaudited. There is no public deployment. The Script Runner uses temporary contract code in an RPC simulation. [Build instructions](docs/development.md) · [Contract interface](docs/contracts.md)

[Apache 2.0](LICENSE) · [Artwork](assets/README.md)
