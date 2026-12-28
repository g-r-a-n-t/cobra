[Cobra](../README.md) / [Documentation](README.md)

# Your first Cobra script

This example runs in the local mode. The [execution modes](modes.md) explain how the same language is hosted for read-only EVM queries, saved fields and external calls.

Start with three measurements and return their whole-number average:

```python
sum([12, 19, 16]) // 3
# => 15
```

That's a complete script. The last expression supplies the answer. Cobra uses checked integers; `//` rounds division down.

**Once Cobra is deployed**, pass that line as text to the interpreter's `evalRepr(bytes)` method through [one RPC call](rpc.md). The contracts compile and execute it. You need neither the Fe toolchain nor a wallet for a read.

**Today**, paste the line into the [offline playground](playground.md) and press **Run**. For the native shell, use a [compatible Fe build](development.md) from the repository root. There is no public interpreter address yet.

```sh
make native
./out/cobra -c 'sum([12, 19, 16]) // 3'
```

## Give the result a name

Bind values with `=`. Return a dictionary when one number would lose useful context.

```python
samples = [12, 19, 16]
total = sum(samples)
{
    'count': len(samples),
    'total': total,
    'average_floor': total // len(samples),
}
# => {'count': 3, 'total': 47, 'average_floor': 15}
```

The trailing comma is allowed. The braces form a dictionary. A `Repr` call displays it as text. A scalar call such as `eval` expects a number, a boolean or no result.

## Make it reusable

Separate the changing inputs from the program. Save this as `average.cobra` or use the [sample file](../examples/average.cobra):

```python
numbers = msg.args
assert len(numbers) > 0
sum(numbers) // len(numbers)
```

`msg.args` contains the integers passed by the caller. The assertion stops execution for an empty input.

```sh
./out/cobra examples/average.cobra -- 12 19 16
./out/cobra examples/average.cobra -- 7 14 21
```

The results are `15` and `14`. To evaluate the same source on the EVM, use `evalWithArgs` with an integer array. To reuse bytecode, call [`compile` once and `executeWithArgs` repeatedly](contracts.md#reuse-a-program).

## Combine functions and comprehensions

A function takes positional parameters. A comprehension builds one result per input. Use this in a file or in the [interactive shell](development.md#interactive-shell).

```python
def count_above(limit):
    return sum(1 for value in [12, 19, 16] if value > limit)

[(limit, count_above(limit)) for limit in [10, 15, 20]]
# => [(10, 3), (15, 2), (20, 0)]
```

## Read a real vault

For a chain-dependent example, use a local fork. An EVM host supplies the chain reads.

The [vault script](../examples/vault_to_weth.cobra) asks how much WETH an sDAI position could buy. Use an Ethereum archive RPC endpoint in `FORK_RPC_URL`. This example runs on a local Anvil fork at a fixed block, with the compiler and interpreter loaded into the simulation. It needs no private key.

```sh
make evm
python3 -B read.py --block 26697252 examples/vault_to_weth.cobra
```

The result at that block includes all 18 WETH decimal places.

```text
'32.496511905696160367'
```

1. The script selects a holder, the sDAI vault and a DAI/WETH pair on Ethereum. It checks that the vault's asset is the pair's first token.
2. `max_redeem` asks how many shares the holder can redeem. `preview_redeem` estimates the DAI those shares would return. At this block the preview was 50,723.694102204356732939 DAI.
3. `reserves` reads the two pool balances in token order. `quote` applies the V2 formula with DAI as input. The second asset of this specific pair is WETH, with 18 decimal places.
4. `format_units` turns the raw result into a string. This calculation neither redeems shares nor executes a trade. A different block, owner or pool can give a different answer.

Try changing `owner` in a copy of the file. For a holder with no redeemable shares, the two conditional expressions avoid asking for a zero-size quote. When changing pools verify the chain, both tokens, token order and decimals. [The general pair example](../examples/pool_quote.cobra) checks both directions.

Next, [compare two routes](examples.md#compare-live-pools), [learn the language](language.md) or [call the interpreter directly](rpc.md).
