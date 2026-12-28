[Cobra](../README.md) / [Documentation](README.md)

# Execution modes

Cobra’s design has **five modes and two deployment models**. Choose based on who should make the call and whether the script needs to remember anything.

- **Shared interpreter.** The design covers read-only queries, both builders and delegatecall. All four use the same stateless interpreter.
- **Owned interpreter.** Deploy your own for saved fields or a dedicated account that holds assets and makes calls.

## One swap in five modes

Suppose a script compares two routes for a swap. Who decides whether to trade, and which address does the router see?

| Mode | Interpreter | Script result or action | Who calls the router? |
| --- | --- | --- | --- |
| [Read-only](#read-only) | Shared | The better quote | Nobody |
| [Transaction builder](#transaction-builder) | Shared | A swap for a wallet to sign | The signing account |
| [Call builder](#call-builder) | Shared | A proposed call for a contract to check | The contract, if it accepts |
| [Delegatecall](#delegatecall) | Shared | A swap performed inside an existing contract | The delegating contract |
| [Owned interpreter](#owned-interpreter) | Your own | A swap from a dedicated account | The owned executor |

## Available today

The [playground](playground.md#read-ethereum-now) can **read Ethereum** and **preview calldata** for either builder. There is no public Cobra address yet. The playground supplies `CobraReader` and the compiler temporarily in an RPC simulation.

For your own deployment, [`Cobra`](contracts.md#saved-fields) saves fields and [`CobraExecutor`](raw-calls.md) runs actions. They are separate contracts today. **Delegatecall, wallet export and structured call results are planned.**

Use the [native CLI](development.md#interactive-shell) to run calculations offline or the [local playground](playground.md#inspect-an-account) to test against sample contracts.

## Shared interpreter

A stateless interpreter can read chain state and use local variables. It keeps no persistent or transient fields. In the shared design, ordinary calls are read-only. Only delegated execution can change other contracts, and it uses the delegating contract’s address.

### Read-only

Ask a question and get a value back. For example, [compare two routes](examples.md#compare-live-pools) and display the larger quote. The reader can inspect balances and call arbitrary methods through `raw_staticcall`.

The playground uses `eth_call` to simulate the run and discard changes. Within that run the reader uses [`STATICCALL`](https://eips.ethereum.org/EIPS/eip-214) to prevent writes during external reads. Changing the simulated caller grants no authority to spend its funds.

### Transaction builder

The user reviews a specific swap before signing. The script computes the destination, ETH value and calldata, including the minimum output and deadline. The wallet would complete the transaction, present it for approval and submit it after signing. A quote can change before inclusion.

### Call builder

A contract could request the same destination, value and calldata, check the router, recipient and spending limits, then issue the call itself. It could do all of this in one transaction and revert if a required check fails.

Both builders can start with [the same preview](examples.md#preview-an-unsigned-call). Today the reader returns a **text representation** of a Cobra dictionary. Its escaped bytes are for inspection. A wallet or contract would need a structured result to consume the plan directly.

### Delegatecall

**Planned.** A vault could authorize a script to compare routes, approve a router, swap, check the received balance and clear the approval in one transaction. The vault would use its own balances and permissions without funding a separate executor.

Suppose Alice calls the vault. The difference is visible even during a read that depends on the caller.

| Vault invocation | Script’s `msg.sender` | Script’s `self.address` | Pool’s `msg.sender` |
| --- | --- | --- | --- |
| Ordinary call | Vault | Interpreter | Interpreter |
| [`DELEGATECALL`](https://eips.ethereum.org/EIPS/eip-7) | Alice | Vault | Vault |

A call builder lets the vault inspect a proposed action before sending it. Delegation gives the script authority to act during execution. The vault must authorize the script and inputs, handle callbacks and propagate failures for an atomic swap.

Delegated code shares the vault’s storage, including [transient storage](https://eips.ethereum.org/EIPS/eip-1153). A transient Cobra field could overwrite a value the vault needs later in the transaction. That’s why the shared design keeps intermediate values in memory for one run.

**Do not delegate to the current contracts.** The reader loads its compiler address from storage, and the executor uses storage for its owner and lock. Under delegation those accesses would refer to the vault’s slots.

## Owned interpreter

Use a deployment you control for values that must survive a call or for a dedicated account that can hold assets. Choose the contract by the capability you need today.

| Contract | What it owns | What a script can do |
| --- | --- | --- |
| [`Cobra`](contracts.md#saved-fields) | Integer fields keyed by caller and name | Preview a change or commit it in a transaction. External reads are static. |
| [`CobraExecutor`](raw-calls.md#build-and-invoke) | Its own address, balances and permissions | The owner can run compiled scripts with zero-value `raw_call`. No saved fields. |

For example, [tracking a personal high](contracts.md#track-a-personal-high) needs a saved price. [Executing a swap](examples.md#execute-a-v3-route-through-cobraexecutor) needs an account the router can charge.

Only the core contract’s successful `commit` or `commitWithArgs` transaction saves fields on-chain. The current playground reader accepts `state.name` but starts it at zero and discards it after each run.

The current executor rejects reentry. Transaction-local fields shared across calls and configurable callbacks are possible extensions for owned deployments.
