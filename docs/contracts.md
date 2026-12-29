[Cobra](../README.md) / [Documentation](README.md)

# Contract interface

The core `Cobra` contract evaluates scripts, executes compiled images and stores [integer fields](#saved-fields) per caller. Calls take zero ETH. Only `commit` and `commitWithArgs` persist changes. See [JavaScript RPC calls](rpc.md) and [a local fork](quickstart.md#value-sdai-shares-in-weth).

[`CobraShared`](modes.md#shared-interpreter) supports display results, `(address,uint256,bytes)` call plans and [delegatecall](modes.md#delegatecall). [`CobraExecutor`](raw-calls.md#build-and-invoke) combines saved fields and external actions for one owner. Only `CobraShared` supports delegation.

## Core methods

`eval` and `execute` return scalars. Their `Repr` variants format any result as bytes. `preview` and `commit` load the caller’s stored fields.

| Solidity call | Result |
| --- | --- |
| `compile(bytes source)` | A bytecode image as `bytes`. |
| `eval(bytes source)` | `(uint8 kind, int256 value)` for a source program. |
| `execute(bytes image)` | The same result for a bytecode image. |
| `evalRepr(bytes source)` | Python-style display as `bytes` for any value, empty for no result. |
| `executeRepr(bytes image)` | The same display for a bytecode image. |
| `preview(bytes image)` | Scalar result using the caller's saved fields. Discards writes. |
| `commit(bytes image)` | Scalar result using the caller's saved fields. Persists changes on success. |

## Arguments

Each execution method also accepts arguments through a `WithArgs` variant. Append `int256[] args` to the original parameters. The return types and state behavior stay the same.

| Input | Scalar | Display |
| --- | --- | --- |
| Source | `evalWithArgs` | `evalReprWithArgs` |
| Bytecode | `executeWithArgs` | `executeReprWithArgs` |
| Bytecode with saved fields | `previewWithArgs`, `commitWithArgs` | — |

`msg.args` is a read-only tuple of up to 64 signed integers. An address occupies one position. Calls without arguments and the interactive shell supply `()`. Out-of-range indices raise error 16. The [ABI tests](../tests/evm_host.py) encode both dynamic parameters.

The scalar methods report a type error for a string, list, tuple or dictionary result. Kind 0 means no result, 1 an integer and 2 a boolean encoded as 0 or 1. `CobraError(uint8 code, uint256 at)` reports a zero-based source byte offset for source methods or an instruction index for bytecode methods. See [errors and limits](errors.md) for every code and how to find the failing expression.

The EVM supplies the immediate caller as `msg.sender` and the interpreter address as `self.address`. Every call starts with fresh variables and collections. The `eval`, `execute` and display methods use temporary, zero-initialized fields. Only `preview`, `commit` and their `WithArgs` variants load saved fields. The interpreter stages changes in memory and writes changed values only after successful execution and scalar result checking. An assertion, malformed image, invalid return type or other failure leaves storage unchanged.

The core contract queries tokens, protocols and adapters through fixed read methods. It cannot transfer funds or call arbitrary selectors. The [trader](defi.md#trade-policies) and [executor](raw-calls.md) are separate owner-controlled contracts.

## Reuse a program

Compile [minimum.cobra](../examples/minimum.cobra) once and pass each quote and tolerance to `executeWithArgs`.

```python
quote, tolerance = msg.args
assert 0 <= tolerance <= 10_000
min_out(quote, tolerance)
```

`source` contains the script encoded as bytes. Each row is an independent RPC call. Decode the `bytes` result from `compile` before passing the image to the interpreter. Remove the ABI offset, length and padding.

| Call | Decoded result |
| --- | --- |
| `evalWithArgs(source, [2000, 50])` | `(1, 1990)` |
| `compile(source)` | A bytecode image. Save it as `image` |
| `executeWithArgs(image, [2000, 50])` | `(1, 1990)` |
| `executeWithArgs(image, [197, 50])` | `(1, 197)` |
| `executeReprWithArgs(image, [197, 50])` | The three ASCII bytes for `197` |

Compilation does not register a script on-chain. Send the image on every replay. Keep the source and the target interpreter version alongside cached bytecode. See [gas measurements](gas.md) for the cost of both paths.

## Saved fields

[The counter example](../examples/counter.cobra) adds the number of nonzero scores in a list to the caller's running total.

The interpreter address, immediate EVM caller and field name identify a field. If a contract forwards a call, its address determines the namespace. All scripts committed by the same caller can change that caller’s fields. Field values are public. Use separate names or deployments for independent applications.

Fields store signed 256-bit integers. Names can contain up to 31 ASCII bytes. Each image can reference 16 distinct fields, including references in skipped branches. This limit also applies to shell history until reset.

### ETH price drawdown

[eth_drawdown.cobra](../examples/eth_drawdown.cobra) reads the ETH/USD feed on Ethereum and uses `state.eth_high` for the highest price the caller has recorded. The feed and one-hour age limit belong to this example. Compare prices only when their currency and scale agree.

Call `compile` with the script once. Then use `preview` with the image and your address as `from`. To record a higher observation, send `commit` with the same image from the same account. The calculation runs again when the transaction executes. There is no background sampling.

| Previously saved high | Sampled ETH/USD | Result in basis points | High after preview | High after commit |
| ---: | ---: | ---: | ---: | ---: |
| Unset | 1,533.03 | 0 | Unset | 1,533.03 |
| 2,000.00 | 1,533.03 | 2,335 | 2,000.00 | 2,000.00 |
| 1,500.00 | 1,533.03 | 0 | 1,500.00 | 1,533.03 |

The [fork test](../tests/mainnet.py) simulates prior highs and reads the feed at Ethereum block 26,697,252. `price_impact` rounds the loss up to a whole basis point. Calling `eval` would start with zero each time and always report a zero drawdown for a valid price. Use `preview` to read a high saved by an earlier commit.

### Record one check-in every 24 hours

[check_in.cobra](../examples/check_in.cobra) uses the block timestamp and two fields that start at zero for each caller.

```python
assert block.timestamp >= state.next
state.next = block.timestamp + 1 day
state.visits += 1
state.visits
```

Compile the file once. Pass the bytecode to `preview` to see what would happen, or send a `commit` transaction to save the changes.

| Caller | Elapsed time | Call | Result | Saved visits for caller |
| --- | --- | --- | --- | ---: |
| Alice | 0 | `preview` | 1 | 0 |
| Alice | 0 | `commit` | 1 | 1 |
| Alice | 1 second | `commit` | Assertion failed | 1 |
| Bob | 1 second | `commit` | 1 | 1 |
| Alice | 24 hours | `commit` | 2 | 2 |

Only a successful `commit` transaction persists changes. An `eth_call` to `commit` discards them. Transaction receipts omit the function result. Use `preview` to inspect a result at a given block. State can change before inclusion.

## ABI for integrators

Use `make evm` to generate `out/evm/Cobra.abi.json` and `out/evm/CobraCompiler.abi.json` from [the Fe contracts](../ingots/cobra_evm/src/lib.fe). The interpreter takes the compiler address as its sole constructor argument. It uses a static call for source input. A bytecode call runs entirely in the interpreter apart from any script reads.

Solidity declarations for display queries follow.

```solidity
interface ICobraCoreViews {
    function evalRepr(bytes calldata source) external view returns (bytes memory);
    function evalReprWithArgs(bytes calldata source, int256[] calldata args)
        external view returns (bytes memory);
}
```
