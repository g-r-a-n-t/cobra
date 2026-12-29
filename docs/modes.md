[Cobra](../README.md) / [Documentation](README.md)

# Execution modes

Reads and call proposals use the state at a selected block. A [program in transaction calldata](transactions.md) can use the results of earlier calls and revert their effects if a later check fails.

[`CobraShared`](../ingots/cobra_defi/src/shared.fe) supports direct reads, both builders and delegation. [`CobraExecutor`](../ingots/cobra_defi/src/raw_executor.fe) holds assets and stores fields for one owner.

## Swap execution by mode

| Mode | Script behavior | Router caller | Saved fields |
| --- | --- | --- | --- |
| [Read-only](#read-only) | Returns the higher output | No call | No |
| [Transaction builder](#transaction-builder) | Prepares an unsigned swap | Signing account, after approval | No |
| [Call builder](#call-builder) | Returns one call for a contract to check | Contract, if it accepts | No |
| [Delegatecall](#delegatecall) | Approves, swaps and checks the result inside a host | Delegating contract | No |
| [Owned interpreter](#owned-interpreter) | Runs the swap and records the received amount | Owned executor | Yes |

## Permissions and risks

The [Script Runner](playground.md#preview-an-unsigned-call) simulates Ethereum reads and builders through `eth_call`. It [compiles executor calldata](transactions.md#compile-executor-calldata) locally. Signing, broadcasting and delegated execution happen outside the runner. The [EVM tests](../tests/modes.py) cover each mode.

| Mode | Main risk | Checks |
| --- | --- | --- |
| Read-only | Misleading data or a stale quote | Chain, block, source contracts and units |
| Transaction builder | A plausible quote can conceal different transfer instructions | Decode the entire payload and verify chain, target, recipient, value, amount and expiry |
| Call builder | A valid tuple can still propose an unauthorized action | Enforce policy in the consuming contract before it calls the target |
| Delegatecall | The script can exercise the host’s external permissions immediately | Authorize exact code and inputs, constrain callbacks and revert on failure |
| Owned interpreter | Scripts share the account’s balances, allowances and field names | Isolate funds, check approvals and review every owner-authorized image |

## Shared interpreter

Deploy `CobraCompiler` first, then `CobraShared(address compiler)` using the creation bytecode from `make evm reader`. Pass zero ETH. Both the compiler and deployment addresses are embedded in the deployed code. Keep the constructor output at its original address. A copy of the runtime installed at another address runs in the delegated context.

| Entry point | Program | ABI result |
| --- | --- | --- |
| `evalReprWithArgs(bytes,int256[])` | Source | `bytes` containing display text |
| `executeReprWithArgs(bytes,int256[])` | Compiled image | `bytes` containing display text |
| `buildCallFromSource(bytes,int256[])` | Source | `(address,uint256,bytes)` |
| `buildCall(bytes,int256[])` | Compiled image | `(address,uint256,bytes)` |

Pass an empty array if the script takes no arguments. The interpreter checks the whole image before executing it. Every shared entry rejects reads and writes of `state.*`, even in unreachable branches. Direct calls and both builder methods reject `raw_call`. Only the two display methods allow it during delegation.

### Read-only

Use a display method to [compare quotes](examples.md#compare-swap-routes) or inspect balances. The script can use built-in reads and [`raw_staticcall`](raw-calls.md#read-an-arbitrary-method). The interpreter uses [STATICCALL](https://eips.ethereum.org/EIPS/eip-214) for external reads. These restrictions also apply when someone sends a transaction directly to the shared address.

### Transaction builder

End the script with **one tuple** containing a nonzero 160-bit destination, a nonnegative integer amount of wei and up to 1,024 bytes of binary calldata. The amount must fit a signed Cobra integer. For example, an ERC-20 transfer uses zero ETH and carries the token amount in its calldata.

```python
token, recipient, amount = msg.args
assert address(recipient) != 0 and amount > 0
data = abi.selector('transfer(address,uint256)') + abi.word(recipient) + abi.word(amount)
(address(token), 0, data)
```

**Transaction** exports JSON with `chainId`, `to`, `value` and `data`. Quantities are hexadecimal strings. The wallet supplies the account, nonce, gas, fees and signature. The transaction contains the precomputed call. If the quote changes before inclusion, Cobra does not recalculate it.

### Call builder

**Call** exports the same proposal without a chain ID. A host contract can retrieve the ABI tuple with `STATICCALL`, validate it, call the target and verify the result in one transaction.

The [Fe integration test](../ingots/cobra_defi/src/tests.fe) builds a call to `set(7)`, verifies that the target is unchanged, checks the address, value, selector and argument, then calls it. A swap host should also verify the path, recipient, minimum output, expiry and balance change. A token transfer can fail without reverting the EVM call.

### Delegatecall

A host can invoke either display method via [DELEGATECALL](https://eips.ethereum.org/EIPS/eip-7). The interpreter detects delegation when the executing address differs from its immutable deployment address. The host must authorize the script and its arguments. Anyone who controls them can direct external calls from the host.

If Alice calls a vault that requests a pool quote, the pool sees a different caller under delegation.

| Vault invocation | Script’s `msg.sender` | Script’s `self.address` | Pool’s `msg.sender` |
| --- | --- | --- | --- |
| Ordinary call | Vault | Interpreter | Interpreter |
| Delegatecall | Alice | Vault | Vault |

A delegated script can use zero-ETH [`raw_call`](raw-calls.md) to approve a router, swap, check the received balance and clear the allowance. Check every required `(ok, reply)` and propagate any failure back through the host. The host controls reentry and must check its own invariants. A script can call the host itself or trigger callbacks through other contracts.

The EVM exposes both the host’s persistent and [transient storage](https://eips.ethereum.org/EIPS/eip-1153) to delegated code. `CobraShared` uses neither. Pin the exact interpreter and compiler you reviewed. Only `CobraShared` is intended for delegation. The [local EVM tests](../tests/modes.py) exercise a forwarding proxy, including caller identity, storage restrictions and rollback.

## Owned interpreter

Deploy your own `CobraExecutor()` when a script needs a dedicated address, saved integer fields or both. The deployer is the owner. Only the owner can submit a compiled image with [`execute(bytes,int256[])`](raw-calls.md#build-and-invoke). The executor rejects delegated use and reentry. It can make zero-ETH calls with its own balances and permissions.

```python
state.runs += 1
state.runs
```

Two successful transactions return 1 and 2. A script failure reverts both saved changes and earlier external effects. A failed `raw_call` returns a status, so assert success if failure must abort the script. All scripts on one executor share the same field names. The executor has no transaction-local field mode or opt-in reentry.

The [core contract](contracts.md#saved-fields) provides per-caller fields through `preview` and `commit`. `CobraReader` is a read-only compatibility contract.
