[Cobra](../README.md) / [Documentation](README.md)

# Execution modes

A Cobra script is source text compiled to versioned bytecode and run by a host. Its last expression supplies a result. The language provides calculations, control flow and structured values; the host decides what the script can read or change. Choose the host according to the authority you want to grant, rather than the kind of application you are building.

## Available today

| Mode | Capabilities | Authority boundary |
| --- | --- | --- |
| [Local CLI](development.md#interactive-shell) and [offline playground](playground.md) | Calculate, inspect bytecode and run against local fixtures. | No live chain access in the plain CLI; local EVM examples use simulated contracts. |
| [Read-only EVM](playground.md#read-ethereum-now) | Read accounts, tokens and arbitrary methods through `raw_staticcall`; return a result. | The reader makes static calls. The browser uses `eth_call` and sends no transaction. |
| [Saved fields](contracts.md#saved-fields) | `preview` reads caller-scoped integer fields; `commit` persists them. | The interpreter owns the storage; a successful `commit` transaction writes it. |
| [Owned executor](raw-calls.md) | Run a precompiled script with `raw_staticcall` and zero-value `raw_call`. | Only the executor's owner can invoke it. External contracts see the executor as `msg.sender`. |

The compiler and EVM contracts are written in Fe. No public Cobra contract is deployed yet. The [hosted playground](playground.md) temporarily supplies the reader and compiler code in an RPC simulation. You can build and deploy your own instance, or run the native CLI locally. These contracts are experimental and unaudited.

## Results are separate from authority

A script can return a scalar or a display representation of a string, collection or bytes. The raw-call host can construct ABI calldata as bytes. **Constructing bytes does not execute a transaction.** The [call plan preview](examples.md#preview-an-unsigned-call) returns a dictionary with a router address, zero ETH value and calldata, but it is not a typed unsigned transaction. The owned executor's `raw_call` does execute a call from its own address. There is no structured unsigned transaction or atomic batch result type yet.

`eth_call` simulates an EVM call without committing its state. A real `STATICCALL` also prevents writes by the callee. The live reader uses static calls for arbitrary methods and has no `raw_call`; the playground's `eth_call` is a simulation, not authorization to act as the chosen `from` address. Built-in reads also use static calls. See [Ethereum context](ethereum.md#context-and-inputs) and [raw calls](raw-calls.md).

## Storage and call risks

| Capability | What to account for |
| --- | --- |
| `state.name` on `Cobra` | Fields are stored under the immediate caller and field name on that interpreter. Different scripts from the same caller share those names. Use a deployment you control when fields are application state. |
| `raw_call` on `CobraExecutor` | It changes external state from the executor's address and can spend assets or allowances held by that address. Its owner must review the script and target. It has no persistent `state` fields and rejects reentrant execution. |
| `DELEGATECALL` | Cobra has no supported delegation mode. Delegated code would run with the host contract's storage and authority, so the current interpreters must not be used as delegatecall helpers. |

The public reader does not persist `state` fields; they start at zero for each invocation. Its host rejects `raw_call`, but currently does **not** reject a script merely for containing `state.name`. The intended stricter read-only profile would reject such scripts before running them. For saved fields, `preview` reads but discards changes; only a successful `commit` transaction persists them. A user-owned interpreter keeps its storage and field names separate from other deployments. See the [contract methods](contracts.md#pick-a-method).

## Proposed extensions

These are design directions, not current features:

- **Call plans:** return structured calldata, unsigned transactions or ordered calls for a caller to inspect and sign. Atomic execution would require a single transaction that reverts as a unit. This would leave execution authority with the caller or wallet.
- **Transaction-local fields:** provide explicitly temporary values across calls in one transaction, with well-defined isolation and lifetime. The current executor rejects reentrant execution; an opt-in callback window would need its own policy. Neither transaction-local fields nor a callback window exist today.
- **Delegated read helper:** if supported later, it would omit Cobra persistent and transaction-local state and need a separate review of host storage, callbacks and bytecode validation. The current runtime is not a safe delegatecall target.

The [language reference](language.md) explains the shared syntax. [Examples](examples.md) include basic calculations, read-only queries and DeFi applications.
