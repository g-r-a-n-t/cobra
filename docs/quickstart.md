[Cobra](../README.md) / [Documentation](README.md)

# Cobra quickstart

The [Script Runner](playground.md) and native CLI both run this calculation offline.

## Integer division

```python
sum([12, 19, 16]) // 3
# => 15
```

The last expression supplies the result. The `//` operator rounds down.

In the Script Runner, select **Examples → Scratchpad**, choose **Local sample EVM**, paste the expression and press **Run**. For the CLI, run these commands from the repository root with a [compatible Fe build](development.md).

```sh
make native
./out/cobra -c 'sum([12, 19, 16]) // 3'
```

## Variables and dictionaries

Use `=` to bind a value. A dictionary can return the count, sum and average together.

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

A `Repr` call formats the dictionary as text. A scalar method such as `eval` accepts an integer, a boolean or no result.

## Script arguments

[average.cobra](../examples/average.cobra) reads its inputs from `msg.args`.

```python
numbers = msg.args
assert len(numbers) > 0
sum(numbers) // len(numbers)
```

An empty argument list fails the assertion.

```sh
./out/cobra examples/average.cobra -- 12 19 16
./out/cobra examples/average.cobra -- 7 14 21
```

The results are `15` and `14`. To evaluate the same source on the EVM, use `evalWithArgs` with an integer array. To reuse bytecode, call [`compile` once and `executeWithArgs` repeatedly](contracts.md#reuse-a-program).

## Functions and comprehensions

The comprehension calls `count_above` for each threshold and collects the results in a list.

```python
def count_above(limit):
    return sum(1 for value in [12, 19, 16] if value > limit)

[(limit, count_above(limit)) for limit in [10, 15, 20]]
# => [(10, 3), (15, 2), (20, 0)]
```

## Value sDAI shares in WETH

The [vault script](../examples/vault_to_weth.cobra) estimates the WETH output from redeeming sDAI for DAI and swapping that DAI. It reads Ethereum block 26,697,252 on a local Anvil fork. No balances change.

Set `FORK_RPC_URL` to an Ethereum archive RPC endpoint.

```sh
make evm
python3 -B read.py --block 26697252 examples/vault_to_weth.cobra
```

The result is denominated in WETH.

```text
'32.496511905696160367'
```

1. Verify that the vault’s underlying token is token 0 in the DAI/WETH pair.
2. Read the holder’s redeemable shares with `max_redeem`. At this block `preview_redeem` returns the equivalent of 50,723.694102204356732939 DAI.
3. Read the reserves in token order and use `uniswap_v2.quote` to calculate the WETH output.
4. Convert the output from base units with `format_units`.

If the holder cannot redeem any shares, the script returns zero without requesting a quote. For pairs with a different token order, see [pool_quote.cobra](../examples/pool_quote.cobra).

[Swap routes](examples.md#compare-swap-routes) · [Language reference](language.md) · [RPC interface](rpc.md)
