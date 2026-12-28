[Cobra](../README.md) / [Documentation](README.md)

# Raw contract calls

The public [CobraReader](../ingots/cobra_defi/src/raw_reader.fe) lets anyone run a read-only source script with arbitrary binary calldata through `raw_staticcall`. The live browser playground temporarily installs this reader in its RPC simulation. The optional [CobraExecutor](../ingots/cobra_defi/src/raw_executor.fe) runs a precompiled script that can also use `raw_call` to change state. Deploy one executor per owner. Only its deployer can run scripts. The target sees the executor as `msg.sender`, so send tokens to that executor or grant allowances to its address when a protocol requires them. The core Cobra interpreter rejects bytes and raw-call extensions with error 26.

These are distinct [execution modes](modes.md). The reader can return ABI bytes without executing a write. The executor actually sends external calls from its own address; it does not return an unsigned transaction for a wallet to sign.

This executor is experimental and unaudited. Test scripts and target contracts on a local EVM before funding an executor. The owner can run any script, including one that transfers all assets held by the executor. Never grant an allowance to the shared Cobra interpreter for this purpose.

## Build and invoke

`make defi` builds `out/evm/CobraExecutor.bin` and its ABI. Deployment takes no constructor arguments and records the deployer as owner. Compile a script with the native CLI or the `CobraCompiler.compile(bytes)` contract method. Submit the image to:

```solidity
execute(bytes image, int256[] args) returns (bytes display)
```

The returned bytes contain Cobra's text representation. `msg.args` supplies up to 64 signed integers, `msg.sender` is the owner, and `self.address` is the executor. There are no persisted `state` fields in this contract. Source code is not compiled during `execute`; send a compiled image. A script failure reverts the transaction, including all its earlier successful raw calls. A failed external call itself returns `(False, revert_data)` so a script can decide whether to assert or recover.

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

`raw_staticcall(target, data)` and `raw_call(target, data)` return `(success, returndata)` with binary `returndata`. Both accept a target address and at most 1,024 calldata bytes, forward up to 2,000,000 gas, and preserve up to 1,024 return or revert bytes. A longer return causes a resource error and reverts the entire transaction. `raw_call` sends zero ETH. The native CLI can build and inspect bytes; EVM reads use `CobraReader`, while state-changing calls require `CobraExecutor`.

For a method with one dynamic `bytes` argument, put its offset in the head and append the tail. Offsets count from the start of the argument block, after the four selector bytes:

```python
payload = bytes.from_hex('0102')
calldata = abi.selector('handle(bytes)') + abi.word(32) + abi.bytes(payload)
len(calldata)  # => 100
```

`abi.bytes` also accepts text and encodes its source bytes. With several arguments, calculate the offset from the size of the complete head. The existing 1,024-byte raw calldata limit still applies.

## Read an arbitrary method

The [V3 pool example](../examples/live_pool_tick_spacing.cobra) runs in the playground's **Live Ethereum** mode. It builds the selector for `tickSpacing()` and decodes the signed ABI word returned by the pool. No owned executor or transaction is needed. `CobraReader` exposes `evalReprWithArgs(bytes,int256[])` for source scripts and `executeReprWithArgs(bytes,int256[])` for compiled images. It rejects `raw_call` with error 26. Its own `raw_staticcall` is an EVM static call, so the callee cannot modify state during that call.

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

The owner must choose the recipient, token and amount carefully. This sample assumes a standard ERC-20 that returns a canonical boolean and debits exactly the requested amount. Arbitrary calls do not automatically validate a target's behavior. For a protocol action, encode its exact ABI and check the resulting balances, shares or position state in the same script.

More complete examples include a read-only [contract wallet signature check](../examples/erc1271_signature.cobra), [token metadata decoder](../examples/erc20_metadata_bytes.cobra), [revert inspector](../examples/revert_inspector.cobra), and an executor-only [V3 multi-hop trade](../examples/v3_multihop_trade.cobra). The trade example's argument layout and fork validation are described in the [example guide](examples.md#execute-a-v3-route-through-cobraexecutor).
