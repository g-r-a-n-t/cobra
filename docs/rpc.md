[Cobra](../README.md) / [Documentation](README.md)

# Cobra over JSON-RPC

These examples use a deployed [core `Cobra` contract](contracts.md) and an RPC endpoint on the same chain. The interpreter calls its compiler, executes the bytecode and returns a result. [`eth_call`](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call) incurs no network fee. The provider sees the source and arguments and can impose request and gas limits.

There is no public Cobra deployment. The [Script Runner](playground.md#compare-weth-quotes) and [local fork](quickstart.md#value-sdai-shares-in-weth) simulate the contracts. The runner uses [`CobraShared`](raw-calls.md#read-an-arbitrary-method), which supports arbitrary read-only ABI calls. See [permissions and risks](modes.md#permissions-and-risks).

## Contract reader

Load the [Cobra ABI](contracts.md) for the deployed interpreter.

1. Select `evalRepr(bytes)` in read mode.
2. Encode `6 * 7` as `0x36202a2037`, with no trailing zero.
3. Decode the response as ABI `bytes`. The payload is `0x3432`, the text `42`. The raw response also includes the ABI offset, length and padding.

`eval(bytes)` returns `(1, 42)` for the same expression. The first number is the integer type tag. `evalRepr` returns display text for any result, including strings, tuples and dictionaries.

## curl

Set `RPC_URL` to the endpoint and `COBRA` to the interpreter address.

```sh
selector=91150cb5
offset=$(printf '%064x' 32)
length=$(printf '%064x' 5)
source=$(printf '%-64s' 36202a2037 | tr ' ' 0)
curl -sS "$RPC_URL" -H 'Content-Type: application/json' --data-binary @- <<EOF_RPC
{"jsonrpc":"2.0","id":1,"method":"eth_call","params":[
  {"to":"$COBRA","data":"0x$selector$offset$length$source"},"latest"
]}
EOF_RPC
```

The [ABI encoding](https://docs.soliditylang.org/en/latest/abi-spec.html) starts with a four-byte function selector. Next come a 32-byte offset and the source length in **bytes**, followed by the source padded on the right to a multiple of 32 bytes. The response has no selector. The three words of `result` after `0x` are shown on separate lines.

```text
0000000000000000000000000000000000000000000000000000000000000020
0000000000000000000000000000000000000000000000000000000000000002
3432000000000000000000000000000000000000000000000000000000000000
```

## JavaScript

This helper encodes a script and optional integer arguments for `eth_call`. It requires `fetch`. In a browser, the RPC endpoint must permit cross-origin requests from the page.

```js
async function cobra(rpc, interpreter, source, args = [], from) {
  const bytes = new TextEncoder().encode(source)
  if (bytes.length > 4096 || args.length > 64) throw Error("Cobra input too large")
  const word = n => BigInt(n).toString(16).padStart(64, "0")
  const signed = value => {
    if (typeof value === "number" && !Number.isSafeInteger(value)) {
      throw Error("Pass large integers as BigInt or strings")
    }
    const n = BigInt(value)
    if (BigInt.asIntN(256, n) !== n) throw Error("Expected int256")
    return word(BigInt.asUintN(256, n))
  }
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("")
  const payload = word(bytes.length) + hex.padEnd(Math.ceil(bytes.length / 32) * 64, "0")
  // evalReprWithArgs(bytes,int256[]) takes two dynamic ABI parameters.
  const data = "0xe373d3de" + word(64) + word(64 + payload.length / 2)
    + payload + word(args.length) + args.map(signed).join("")
  const response = await fetch(rpc, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      jsonrpc: "2.0", id: 1, method: "eth_call",
      params: [{to: interpreter, from, data}, "latest"]
    })
  })
  if (!response.ok) throw Error("HTTP " + response.status)
  const {result, error} = await response.json()
  if (error) throw Error(JSON.stringify(error))
  if (!result || !result.startsWith("0x" + word(32)) || result.length < 130) {
    throw Error("Check the chain, interpreter address and ABI")
  }
  const size = Number(BigInt("0x" + result.slice(66, 130)))
  if (result.length !== 130 + Math.ceil(size / 32) * 64) throw Error("Bad result size")
  const output = result.slice(130, 130 + 2 * size).match(/../g) || []
  return new TextDecoder().decode(Uint8Array.from(output, h => parseInt(h, 16)))
}
```

Set `rpc` and `interpreter` to strings for your instance. Each call returns a JavaScript string. Use `BigInt` or strings for addresses and large amounts to avoid losing low bits in a JavaScript number.

```js
await cobra(rpc, interpreter, "6 * 7")
// "42"

await cobra(rpc, interpreter, "min_out(msg.args[0], msg.args[1])", [500000000000000000n, 50])
// "497500000000000000"

const ownerAddress = "0xa478c2975ab1ea89e8196811f51a7b7ade33eb11"
const tokenAddress = "0x6b175474e89094c44da98b954eedeac495271d0f"
await cobra(rpc, interpreter, `
owner, token = msg.args
amount = erc20.balance_of(token, owner)
format_units(amount, erc20.decimals(token))
`, [ownerAddress, tokenAddress])
```

The last example uses the DAI/WETH pair as an account and reads its DAI balance on Ethereum. It changes with the block. The optional fifth argument sets the simulated `msg.sender` address. A simulated sender is not proof of account ownership. Use the [contract interface](contracts.md#saved-fields) for caller-specific state. The helper never submits a transaction.

## RPC errors

- An empty RPC result (`0x`) usually means you called an address without code. Check `eth_chainId` and `eth_getCode` for the same block. A valid empty Cobra result is still ABI encoded.
- A revert beginning with `0xfc5ec2c0` carries [a Cobra error number and location](errors.md). Other reverts can originate outside the interpreter.
- An HTTP error or browser CORS failure happens before a result reaches the script. Check your provider URL, permissions and limits.
- To reduce the work per repeated call, [request bytecode once](contracts.md#reuse-a-program) and keep it on the client. The on-chain compiler can produce it too.
