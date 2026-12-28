<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

**Cobra is a small Python-like scripting language for Ethereum.** A script can read contracts, compare results and build calldata. Its last executed expression supplies the result. [Try it in the playground](https://g-r-a-n-t.github.io/cobra/) without installing a compiler or connecting a wallet.

Start with **Inspect an account** in the playground. On the local EVM, enter `0xcafe` in **Arguments** and press **Run** to see an account with 3 ETH.

```python
account = address(msg.args[0])
{
    'address': hex_address(account),
    'ether': format_units(account.balance, 18),
    'has_code': account.has_code,
    'block': block.number,
}
```

## Five execution modes, two deployment models

Cobra’s design lets four modes share one **stateless interpreter**. Direct calls only read and return results. A contract could use delegatecall to act from its own address. Deploy **your own interpreter** for saved fields or a dedicated account.

| Mode | Interpreter | Use it to |
| --- | --- | --- |
| [Read-only](docs/modes.md#read-only) | Shared | Query Ethereum and return a result. |
| [Transaction builder](docs/modes.md#transaction-builder) | Shared | Prepare a transaction for a wallet to sign. |
| [Call builder](docs/modes.md#call-builder) | Shared | Prepare a call for a contract to check and execute. |
| [Delegatecall](docs/modes.md#delegatecall) | Shared | Run a script as an existing contract, using its assets and permissions. |
| [Owned interpreter](docs/modes.md#owned-interpreter) | Your own | Save fields across calls or act from a dedicated address. |

**Available today.** Try [live reads](docs/playground.md#read-ethereum-now) or [preview calldata](docs/playground.md#preview-an-unsigned-call) in the playground. Saved fields and external actions use separate contracts. Wallet export, structured call results and delegatecall are planned. [Compare all five modes using one swap](docs/modes.md).

## Language

The compiler and bounded runtime are written in [Fe](https://github.com/argotorg/fe). Single-file scripts support checked signed 256-bit integers, immutable collections, functions and control flow. The native CLI and EVM interpreter run the same versioned Cobra bytecode.

**[Quickstart](docs/quickstart.md)** · [Language](docs/language.md) · [Examples](docs/examples.md) · [Ethereum](docs/ethereum.md) · [DeFi](docs/defi.md) · [All docs](docs/README.md)

Contracts are experimental and unaudited. There is no public deployment yet. The playground simulates the contracts over RPC for live queries. [Build locally](docs/development.md) or [inspect the contract interface](docs/contracts.md).

[Apache 2.0](LICENSE) · [Artwork](assets/README.md)
