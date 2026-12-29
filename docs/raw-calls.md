[Cobra](../README.md) / [Documentation](README.md)

# Raw contract calls

Encoding calldata produces bytes. Invoking the target requires a call. The [execution mode](modes.md) determines which account makes that call and which permissions it has.

| Task | Contract | Caller seen by target |
| --- | --- | --- |
| [Build a call](examples.md#preview-an-unsigned-call) | [`CobraShared`](../ingots/cobra_defi/src/shared.fe) | Nothing is sent to the proposed destination. |
| Read with `raw_staticcall` | `CobraShared`, `CobraReader` or `CobraExecutor` | A static call from the account running the script. |
| Act with `raw_call` under [delegation](modes.md#delegatecall) | `CobraShared` display methods | A zero-ETH call from the delegating host. |
| Act with `raw_call` as an owner | [`CobraExecutor`](../ingots/cobra_defi/src/raw_executor.fe) | A zero-ETH call from the executor, authorized by its owner. |

The Script Runner can [export a call or unsigned transaction](playground.md#preview-an-unsigned-call). Direct calls to `CobraShared` always reject `raw_call`. The [core contract](contracts.md) rejects byte and raw-call extensions with error 26.

Deploy one executor per owner. Only the deployer can run scripts. The target sees the executor as `msg.sender`, so a script can spend assets or use permissions held by the executor. Test scripts and target contracts on a local EVM before funding an executor. Never grant allowances to a public reader.

## Build and invoke

`make defi` builds `out/evm/CobraExecutor.bin` and its ABI. Deployment takes no constructor arguments and records the deployer as owner. Compile a script with the native CLI or the `CobraCompiler.compile(bytes)` contract method. Submit the image to:

```solidity
execute(bytes image, int256[] args) returns (bytes display)
```

The returned bytes contain Cobra's text representation. `msg.args` supplies up to 64 signed integers, `msg.sender` is the owner and `self.address` is the executor. All owner-authorized scripts share saved integer fields on this deployment. `execute` takes a compiled image and rejects reentry and delegated invocation. A script failure reverts field changes and earlier successful raw calls. An external call that fails returns `(False, revert_data)` so a script can decide whether to assert or recover.

The executor reports `CobraRawError(uint8 code,uint256 at)` with a zero-based bytecode instruction index. Keep the source and compiled image together so the index can be traced back to the expression. The same [error codes](errors.md) apply.

## Bytes and ABI helpers

| Cobra expression | Result |
| --- | --- |
| `bytes.from_hex('0xa9059cbb')` | Binary bytes from an even number of hex digits, with or without `0x` |
| `abi.selector('transfer(address,uint256)')` | Four Keccak selector bytes for the exact signature string |
| `abi.word(value)` | One 32-byte ABI word, using signed two's-complement for negative integers |
| `abi.bytes(data)` | ABI tail for dynamic `bytes` or text: length word, data, then zero padding to a 32-byte boundary |
| `abi.uint(data, offset)` | Decode an unsigned word at byte offset, requiring a result at most 2²⁵⁵ − 1 |
| `abi.int(data, offset)` | Decode a signed 256-bit word at byte offset |

Bytes support length, indexing, slicing, equality, membership and concatenation. Indexing returns one byte as `bytes`; display escapes every byte as `b'\x..'`. Use `address(x)` before encoding an address. `abi.selector` hashes its input verbatim, so spell the canonical ABI signature exactly.

`raw_staticcall(target, data)` and `raw_call(target, data)` return `(success, returndata)` with binary `returndata`. Both accept a target address and at most 1,024 calldata bytes, forward up to 2,000,000 gas, and preserve up to 1,024 return or revert bytes. A longer return causes a resource error and reverts the execution. `raw_call` sends zero ETH. The native CLI can build and inspect bytes offline.

For a method with one dynamic `bytes` argument, put the offset in the head and append the encoded bytes. The offset is relative to the argument block, which starts after the four-byte selector.

```python
payload = bytes.from_hex('0102')
calldata = abi.selector('handle(bytes)') + abi.word(32) + abi.bytes(payload)
len(calldata)  # => 100
```

`abi.bytes` also accepts text and encodes its source bytes. With several arguments, calculate the offset from the size of the complete head. The existing 1,024-byte raw calldata limit still applies.

## Read an arbitrary method

The [V3 pool example](../examples/live_pool_tick_spacing.cobra) runs in **Ethereum**. It builds the selector for `tickSpacing()` and decodes the signed ABI word. Use `CobraShared.evalReprWithArgs(bytes,int256[])` for source or `executeReprWithArgs(bytes,int256[])` for a compiled image.

## Transfer a token

[raw_transfer.cobra](../examples/raw_transfer.cobra) reads the executor's ERC-20 balance, calls `transfer(address,uint256)` with ABI-encoded arguments, checks the boolean reply, and reads its balance again. Supply the token address, recipient and amount as `msg.args` after sending standard ERC-20 tokens to the executor.

```python
# Run through an owner-controlled CobraExecutor holding a standard ERC-20.
token, recipient, amount = msg.args
balance = abi.selector('balanceOf(address)') + abi.word(self.address)
ok, before_data = raw_staticcall(token, balance)
assert ok
before = abi.uint(before_data, 0)
assert 0 < amount <= before

transfer = abi.selector('transfer(address,uint256)') + abi.word(recipient) + abi.word(amount)
ok, result = raw_call(token, transfer)
assert ok and abi.uint(result, 0) == 1

ok, after_data = raw_staticcall(token, balance)
assert ok and abi.uint(after_data, 0) + amount == before
amount
```

This script assumes an ERC-20 that returns a canonical boolean and debits the requested amount. A successful call alone does not establish that funds moved. Check the token, recipient and amount before execution and verify the balance change in the script.

Related scripts include the [contract wallet signature check](../examples/erc1271_signature.cobra), [token metadata decoder](../examples/erc20_metadata_bytes.cobra), [revert inspector](../examples/revert_inspector.cobra) and [V3 swap](../examples/v3_multihop_trade.cobra). The [example guide](examples.md#execute-a-v3-route-through-cobraexecutor) lists the swap arguments and checks.
