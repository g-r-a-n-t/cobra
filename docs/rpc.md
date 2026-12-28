[Cobra](../README.md) / [Documentation](README.md)

# Call Cobra without a local compiler

A deployed **interpreter address** and an Ethereum RPC endpoint on the same chain are enough. The interpreter asks its compiler contract to translate the source, then runs the bytecode and returns your result. You pay no network fee for [`eth_call`](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call). Your RPC provider can still impose gas or request limits and see the source and arguments.

This walkthrough uses the core interpreter's read methods. For arbitrary read-only ABI calls use [CobraReader](raw-calls.md#read-an-arbitrary-method); for saved fields and external actions, compare [execution modes](modes.md).

**There is no public Cobra address yet.** Use the following examples with an existing instance you trust. To run a script today without deploying anything, follow the [local fork walkthrough](quickstart.md#read-a-real-vault).

## With a contract reader

If you have a contract UI with the [Cobra ABI](contracts.md), try one call first. Use the example on the chain where the interpreter is deployed.

1. Select the interpreter on the correct chain. Choose `evalRepr(bytes)` in read mode.
2. Enter the source `6 * 7` as the bytes `0x36202a2037`. There is no Solidity wrapper, filename or trailing zero.
3. Read the result. A UI that decodes the ABI will show `0x3432`, the text `42`. A UI that shows the full RPC response includes the ABI offset, length and padding too.

Use `eval(bytes)` with the same input if you want two numbers, `(1, 42)`. The first is the integer type tag. `evalRepr` works for any result, including strings, tuples and dictionaries. Its output uses Cobra notation. Treat it as display text.

## With curl

This is the same `evalRepr(bytes)` call, encoded for an ordinary JSON-RPC endpoint. Set `RPC_URL` and `COBRA` to your endpoint and interpreter address. You need no wallet, private key or language tooling.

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

## With a browser

The helper below accepts a script of any supported length and optional integer arguments. It uses standard JavaScript and `fetch`. Run it in a trusted page with access to your RPC endpoint or in a JavaScript runtime with `fetch`. A browser needs the endpoint to permit cross-origin requests. The only RPC method used is `eth_call`.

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

## If the call fails

- An empty RPC result (`0x`) usually means you called an address without code. Check `eth_chainId` and `eth_getCode` for the same block. A valid empty Cobra result is still ABI encoded.
- A revert beginning with `0xfc5ec2c0` carries [a Cobra error number and location](errors.md). Other reverts can originate outside the interpreter.
- An HTTP error or browser CORS failure happens before a result reaches the script. Check your provider URL, permissions and limits.
- To reduce the work per repeated call, [request bytecode once](contracts.md#reuse-a-program) and keep it on the client. The on-chain compiler can produce it too.
