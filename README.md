<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

**Cobra is a small Python-like scripting language with a bounded runtime.** Scripts are single-file, use checked signed 256-bit integers rather than floating point, and return their last executed expression. They also have immutable collections, functions and control flow. A compiler written in [Fe](https://github.com/argotorg/fe) produces versioned Cobra bytecode for a native CLI or Fe-written EVM interpreter. The **host you choose** determines whether a script can read Ethereum, save fields or make external calls.

```python
values = msg.args
assert len(values) > 0
sum(values) // len(values)
```

With arguments `12, 19, 16`, this returns `15`. The same bytecode can be reused with new arguments.

## Choose a mode

| Mode | What it does | Start here |
| --- | --- | --- |
| Local | Run calculations in the CLI or offline playground. | [Quickstart](docs/quickstart.md) |
| Read-only EVM | Query chain state and call arbitrary read-only ABI methods. A shared reader can serve many users. | [Live playground](docs/playground.md#read-ethereum-now) |
| Saved fields | Preview or commit caller-scoped integers in a Cobra interpreter. Use an instance you control for application state. | [Saved fields](docs/contracts.md#saved-fields) |
| External actions | Run precompiled bytecode through an owner-controlled executor that can make zero-value contract calls. | [Raw calls](docs/raw-calls.md) |

[Execution modes and their risks](docs/modes.md) explains exactly what each host can do, who appears as `msg.sender`, and which ideas are still proposals. Returning a value, returning calldata and executing a call are different capabilities; Cobra currently returns values and can build bytes, while an owned executor can actually send calls.

**[Try the live playground](https://g-r-a-n-t.github.io/cobra/)** · [Language](docs/language.md) · [Examples](docs/examples.md) · [Ethereum](docs/ethereum.md) · [DeFi](docs/defi.md) · [All docs](docs/README.md)

**Status:** Experimental and unaudited. There is no public Cobra contract deployment yet. The browser reads Ethereum through an RPC `eth_call` with temporary code overrides; it sends no transaction. [Build and run locally](docs/development.md) or [read the contract interface](docs/contracts.md).

[Apache 2.0](LICENSE) · [Artwork](assets/README.md)
