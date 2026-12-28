[Cobra](../README.md) / [Documentation](README.md)

# Contract interface

[Make a read-only call from JavaScript](rpc.md) or [try an example on a fork](quickstart.md#read-a-real-vault). Send these calls to the **Cobra interpreter**. It delegates source compilation to its configured compiler. Send zero ETH. Only `commit` and `commitWithArgs` can write storage.

Choose an [execution mode](modes.md) before deploying. `Cobra` is the host for caller-scoped saved integers; an application using them should control its interpreter deployment. The separate reader and executor have different capabilities.

## Pick a method

For a one-off query, start with `evalRepr`. If a contract will consume a scalar number, choose `eval`. Use `execute` for repeated calls with cached bytecode. Only `preview` and `commit` and their argument variants read the caller’s stored fields.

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

The read-only tuple `msg.args` holds up to 64 signed integers for the current call. Addresses fit in one argument. The original methods and the interactive shell supply `()`. Missing positions raise an index error. The argument count limit applies even if a program never reads `msg.args`. The [ABI tests](../tests/evm_host.py) show how to encode both dynamic parameters.

The scalar methods report a type error for a string, list, tuple or dictionary result. Kind 0 means no result, 1 an integer and 2 a boolean encoded as 0 or 1. `CobraError(uint8 code, uint256 at)` reports a zero-based source byte offset for source methods or an instruction index for bytecode methods. See [errors and limits](errors.md) for every code and how to find the failing expression.

The EVM supplies the immediate caller as `msg.sender` and the interpreter address as `self.address`. Every call starts with fresh variables and collections. The `eval`, `execute` and display methods use temporary, zero-initialized fields. Only `preview`, `commit` and their `WithArgs` variants load saved fields. The interpreter stages changes in memory and writes changed values only after successful execution and scalar result checking. An assertion, malformed image, invalid return type or other failure leaves storage unchanged.

The shared interpreter can query tokens, protocols and adapters and update its own caller-scoped fields. Its scripts cannot transfer funds, call arbitrary selectors, change another contract’s state or delegate account authority. The interpreter is nonpayable. The [trader](defi.md#trade-policies) and [raw-call executor](raw-calls.md) are separate owner-controlled contracts. All contracts are experimental and unaudited.

## Reuse a program

Suppose you want to check dozens of different quotes against the same tolerance. You can ask the interpreter for bytecode over RPC. No compiler needs to run on your machine.

```python
quote, tolerance = msg.args
assert 0 <= tolerance <= 10_000
min_out(quote, tolerance)
```

Here `source` is the text of [minimum.cobra](../examples/minimum.cobra) encoded as bytes. Each row represents an independent read-only call to the same interpreter. Decode the returned `bytes` once before passing the image back. Keep the image itself, without the ABI offset, length or padding.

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

Each field belongs to the **immediate EVM caller**. All scripts run by that caller on the same interpreter share a namespace. A forwarding contract is itself the caller. Fields are visible on-chain, and any program the caller commits can change its fields. Only run code you trust against your saved data. A caller can write signed 256-bit integers, including negative values, to fields with identifiers up to 31 ASCII bytes. Strings, lists, tuples, dictionaries and booleans cannot be stored. One bytecode image may reference up to 16 distinct field keys, including in skipped code. This also bounds the shell history until reset.

The effective key is the interpreter address, immediate caller and field name. A private deployment separates one application's field namespace from another's; it does not separate two scripts sent by the same caller to that deployment. Give independent scripts distinct field names or instances.

### Track a personal high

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

Use this as a personal log. Any other script the caller commits can also change these fields. An `eth_call` to `commit` discards changes. Only a successful transaction persists fields. A transaction receipt does not expose the function return directly. Use `preview` to inspect a prospective result. The chain can change between simulation and inclusion.

## ABI for integrators

Use `make evm` to generate `out/evm/Cobra.abi.json` and `out/evm/CobraCompiler.abi.json` from [the Fe contracts](../ingots/cobra_evm/src/lib.fe). The interpreter takes the compiler address as its sole constructor argument. It uses a static call for source input. A bytecode call runs entirely in the interpreter apart from any script reads.

For a client that only needs human-readable queries, the following two Solidity interface declarations suffice.

```solidity
interface ICobraReader {
    function evalRepr(bytes calldata source) external view returns (bytes memory);
    function evalReprWithArgs(bytes calldata source, int256[] calldata args)
        external view returns (bytes memory);
}
```
