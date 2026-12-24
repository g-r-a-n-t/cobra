[Cobra](../README.md) / [Documentation](README.md)

# Your first Cobra script

Suppose a swap would return 0.5 ETH. How little could you receive while staying within a 0.5% tolerance?

```python
min_out(0.5 ether, 50)
# => 497500000000000000
```

That's a complete script. The last expression supplies the answer. `ether` converts a decimal literal to wei. The second argument is in basis points, so `50` means half a percent. `min_out` rounds up to keep the floor inside the tolerance.

**Once Cobra is deployed**, pass that line as text to the interpreter's `evalRepr(bytes)` method through [one RPC call](rpc.md). The contracts compile and execute it. You need neither the Fe toolchain nor a wallet for a read.

**Today**, paste the line into the [offline playground](playground.md) and press **Run**. For the native shell, use a [compatible Fe build](development.md) from the repository root. There is no public interpreter address yet.

```sh
make native
./out/cobra -c 'min_out(0.5 ether, 50)'
```

## Give the result a name

Bind values with `=`. Use `format_units` when a person will read the result. Keep amounts as integers while computing.

```python
quote = 0.5 ether
floor = min_out(quote, 50)
{
    'minimum_eth': format_units(floor, 18),
    'room_in_wei': quote - floor,
}
# => {'minimum_eth': '0.497500000000000000', 'room_in_wei': 2500000000000000}
```

The trailing comma is allowed. The braces form a dictionary. A `Repr` call displays it as text. A scalar call such as `eval` expects a number, a boolean or no result.

## Make it reusable

Separate the changing inputs from the program. Save this as `minimum.cobra` or use the [sample file](../examples/minimum.cobra).

```python
quote, tolerance = msg.args
assert 0 <= tolerance <= 10_000
min_out(quote, tolerance)
```

`msg.args` contains the integers passed by the caller. The first line requires exactly two. An assertion stops execution if its condition is false.

```sh
./out/cobra examples/minimum.cobra -- 2000 50
./out/cobra examples/minimum.cobra -- 197 50
```

The results are `1990` and `197`. Losing just one unit from 197 would exceed 0.5%. To evaluate the same source on the EVM, use `evalWithArgs` with the array `[197, 50]`. To reuse bytecode, call [`compile` once and `executeWithArgs` repeatedly](contracts.md#reuse-a-program).

## Compare several tolerances

A function takes positional parameters. A comprehension builds one result per input. Use this in a file or in the [interactive shell](development.md#interactive-shell).

```python
def limit(rate):
    return min_out(2_000, rate)

[(rate, limit(rate)) for rate in [10, 25, 50, 100]]
# => [(10, 1998), (25, 1995), (50, 1990), (100, 1980)]
```

## Read a real vault

The [README script](../examples/vault_to_weth.cobra) asks how much WETH an sDAI position could buy. Use an Ethereum archive RPC endpoint in `FORK_RPC_URL`. This example runs on a local Anvil fork at a fixed block, with the compiler and interpreter loaded into the simulation. It needs no private key.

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
