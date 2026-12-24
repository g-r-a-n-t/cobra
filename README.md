<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

Cobra is a Python-like scripting language for DeFi on the Ethereum Virtual Machine (EVM). Its compiler and interpreter are smart contracts written in [Fe](https://github.com/argotorg/fe). Once those contracts are deployed, anyone can run a new script by sending source or precompiled bytecode to the interpreter.

[Try it locally](#try-it-locally) · [Ethereum scripts](#ethereum-scripts) · [DeFi guide](DEFI.md) · [Gas usage](#gas-usage) · [Contract interface](#contract-interface) · [Language](#language)

## Which swap route wins after gas?

Two routes sell the same amount of a token for ETH. A second hop gets you an extra 0.0006 ETH but uses 80,000 more gas. [Compare the quotes](examples/compare_routes.cobra) at three gas prices.

```python
def best_route(gas_price):
    direct = 0.5000 ether - 110_000 * gas_price
    two_hops = 0.5006 ether - 190_000 * gas_price
    return 'two hops' if two_hops > direct else 'direct'

[best_route(p) for p in [5 gwei, 7.5 gwei, 10 gwei]]
```

The result is `['two hops', 'direct', 'direct']`. At 5 gwei the extra hop costs 0.0004 ETH, so you keep 0.0002 ETH more. At 7.5 gwei the routes tie and the script picks the direct route. At 10 gwei the direct route wins outright.

The quotes and swap gas figures are sample inputs. Cobra does the arithmetic in integer wei. For real quotes, [read pool reserves](examples/pool_quote.cobra) or [check a wallet and vault against a price feed](examples/defi_portfolio.cobra). The interpreter has no spending authority. An optional [owner-controlled trader](DEFI.md#trade-policies) can use a script to decide whether to execute a swap.

## Try it locally

With Fe on your `PATH`, run the comparison locally and compile the same file for the EVM.

```sh
make native
./out/cobra examples/compare_routes.cobra
./out/cobra compile examples/compare_routes.cobra out/routes.cob
./out/cobra run out/routes.cob
```

Both runs print the same list. To run it on the EVM, pass the contents of `out/routes.cob` to `executeRepr(bytes)` or the source file to `evalRepr(bytes)`. These methods return display text as bytes. For an integer or boolean, use `execute` or `eval`.

With Python 3 and Anvil installed, run `make compare` to try the examples on a local EVM and see their [gas usage](#gas-usage). No wallet or RPC endpoint is needed.

Build the contracts and try two tests in Fe's local EVM. The first checks persistence, caller isolation and rollback. The second reads a sample token contract and records the sum of two balances.

```sh
make evm
fe test -O 2 --filter account_state .
fe test -O 2 --filter token_queries .
```

Use a build of Fe with `core::reflect`. We tested Fe 26.7.0 at [`38e20cfba`](https://github.com/argotorg/fe/commit/38e20cfbafc74267a8f70cc9e07e2cb1d4dfeffc). The Makefile prefers the adjacent development build when present. Set `FE=/path/to/fe` to choose the compiler for `make`.

## Ethereum scripts

### Check a swap before signing

Suppose a router quotes 0.5 ETH for 25.50 tokens. [Check the balance and allowance](examples/swap_check.cobra), then calculate the minimum output for a 50 basis point (0.5%) tolerance.

```python
token = 0x1001
router = 0x1003
amount = units("25.50", erc20.decimals(token))
assert erc20.balance_of(token, msg.sender) >= amount
assert erc20.approved(token, msg.sender, router, amount)

quote = 0.5 ether
tolerance_bps = 50
muldiv_up(quote, 10_000 - tolerance_bps, 10_000)
```

Replace the token and router addresses and supply your own quote. When simulating `eval` with `eth_call`, set `from` to the wallet you want to check. Each run reads the token's decimals, balance and allowance. Either failed assertion stops execution. With the sample quote, success returns **497,500,000,000,000,000 wei** (0.4975 ETH). If the calculation falls between two whole wei, `muldiv_up` rounds up to preserve the minimum.

The result is a number you can pass to a router separately. The quote can go stale. For just the yes/no allowance check, see [check_allowance.cobra](examples/check_allowance.cobra).

### Find the first token with a full unit available

[Check a list of ERC-20s](examples/first_funded.cobra) in order of preference. Stop as soon as the caller has at least one whole token.

```python
tokens = [0x1003, 0x1002, 0x1001]
for token in tokens:
    if not token.has_code:
        continue
    if erc20.balance_of(token, msg.sender) >= units('1', erc20.decimals(token)):
        break
else:
    token = 0
token
```

In the local EVM example, `continue` skips `0x1003` because it has no code. The caller holds 0.35 of `0x1002` and 25.50 of `0x1001`, so `break` leaves `token` set to `0x1001`. If the loop finishes without a match, `else` sets the result to zero. Use known token addresses. A contract with code can still fail a token read, which stops the script.

For a single known token, `erc20.balance_of(token, msg.sender) if token.has_code else 0` skips the balance call when the address has no code. The same precompiled script will query the balance once the token is deployed.

### Check several token balances in one call

[Return a bit mask](examples/token_mask.cobra) with one bit per address in a watchlist. Each set bit means the caller holds a nonzero balance of that token.

```python
tokens = [0x1001, 0x1003, 0x1002]
funded = 0
for i, token in enumerate(tokens):
    if token.has_code and erc20.balance_of(token, msg.sender) > 0:
        funded |= 1 << i
funded
```

In the local example the first and third tokens have balances. The middle address has no code, so the script skips that call. The result is `5` (binary `0b101`). Test position `i` with `funded & (1 << i) != 0`. This mask can hold 255 positions, numbered 0 through 254, in a positive signed integer. A token read that fails stops the script.

### Reuse a watchlist with different owners and tokens

Compile [token_watch.cobra](examples/token_watch.cobra) once. The first argument is the owner address. The remaining arguments are ERC-20 contract addresses. Each read returns a success flag and a raw token balance.

```python
owner = msg.args[0]
balances = {
    token: erc20.try_balance_of(token, owner)
    for token in msg.args[1:]
}
{
    hex_address(token): amount
    for token, (ok, amount) in balances.items()
    if ok and amount
}
```

Pass the image and the signed integer array `[owner, 0x1001, 0x1003, 0x1002]` to `executeReprWithArgs`. With the local fixtures the result contains 25,500,000 base units for `0x1001` and 35 for `0x1002`. The middle address has no code. The final comprehension omits failed reads and zero balances. Return `balances` to see which addresses failed.

The same bytecode works for a different owner or token list. The caller chooses the owner explicitly, and `msg.sender` still identifies the immediate caller.

### Compare two quotes after fees

[Compare two offers for the same trade](examples/net_quotes.cobra). Each row gives the venue, the gross ETH output and a fee in basis points. The function returns both the amount you keep and the fee.

```python
def after_fee(gross, rate):
    fee = bps(gross, rate)
    return gross - fee, fee

quotes = [('A', 0.5 ether, 30), ('B', 0.4995 ether, 5)]
best, net, fee = '', 0, 0
for venue, gross, rate in quotes:
    candidate, charge = after_fee(gross, rate)
    if candidate > net:
        best, net, fee = venue, candidate, charge

best, format_units(net, 18), format_units(fee, 18)
```

Venue A offers more ETH up front but leaves only 0.4985 ETH after fees. Venue B wins. The result is `('B', '0.499250250000000000', '0.000249750000000000')`. The script uses sample quotes, excludes gas and places no orders.

### Split a payment down to the last unit

Suppose a token has six decimal places. If you [split 100 tokens three ways](examples/split.cobra), paying everyone 33.333333 would leave one unit behind.

```python
total = units("100", 6)
people = 3
share = total // people
extra = total % people
payouts = [share + (i < extra) for i in range(people)]
assert sum(payouts) == total
[format_units(p, 6) for p in payouts]
```

The result is `['33.333334', '33.333333', '33.333333']`. The first `extra` recipients each get one additional unit because `True` adds 1 and `False` adds 0. Try `./out/cobra examples/split.cobra` locally.

### Record one check-in every 24 hours

[check_in.cobra](examples/check_in.cobra) uses the block timestamp and two fields that start at zero for each caller.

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

Use this as a personal log. Any other script the caller commits can also change these fields. See [account state](#account-state) for the sharing rules.

## Read a DeFi position

[The portfolio script](examples/defi_portfolio.cobra) reports a wallet's DAI, the underlying value of its sDAI, how much it could redeem and its Aave account data. It checks the vault asset and the age of the price feed. It keeps Aave's base units separate from the dollar estimate.

With Python 3, Anvil and `FORK_RPC_URL` set to an Ethereum archive endpoint, run the script at a fixed block. The six arguments are the account, token, vault, price feed, lending pool and maximum feed age in seconds.

```sh
make evm
python3 -B read.py --block 26697252 examples/defi_portfolio.cobra \
  0x4c612e3b15b96ff9a6faed838f8d07d479a8dd4c \
  0x6b175474e89094c44da98b954eedeac495271d0f \
  0x83f20f44975d03b1b09e64809b757c47f942beea \
  0xaed0c38402a5d19df6e4c03f4e2dced6e29c1ee9 \
  0x87870bca3f3fd6335c3f4ce8392d69350b4fa4e2 86400
```

At this block the example account holds shares worth **50,723.694102204356732939 DAI**. The redemption preview matches that amount. Try changing `86400` to `1` to see the freshness check fail on line 7.

[read.py](read.py) runs the EVM contracts on a local fork using `eth_call`. It needs no wallet or key. Omit `--block` for the fork tip. See the [DeFi guide](DEFI.md) for pool quotes, vault limits, price checks, adapters and simulated trades.

## Gas usage

For a read-only query, use [`eth_call`](https://ethereum.org/developers/docs/apis/json-rpc/#eth_call). It costs no ETH in network fees and discards any writes. To save fields on-chain, send a transaction to `commit`.

The table shows **gas used by one simulated transaction per complete script**, including calldata and transaction overhead. Each column is an alternative way to run it once.

| Program | Send source | Send precompiled bytecode |
| --- | ---: | ---: |
| `bps(0.025 ether, 30)` | 71,933 | 33,784 |
| [Check an allowance](examples/check_allowance.cobra) | 219,573 | 63,303 |
| [Check a swap and calculate minimum output](examples/swap_check.cobra) | 374,671 | 93,248 |
| [Check a list of token balances](examples/token_mask.cobra) | 375,364 | 151,605 |
| [Watch three tokens with runtime arguments](examples/token_watch.cobra) | 692,618 | 393,983 |
| [Find the first funded token](examples/first_funded.cobra) | 405,891 | 153,502 |
| [Compare routes at three gas prices](examples/compare_routes.cobra) | 458,910 | 204,331 |
| [Read and format two token balances](examples/portfolio.cobra) | 580,913 | 313,897 |
| [Split a payment and format three amounts](examples/split.cobra) | 601,364 | 271,853 |
| [Compare two quotes after fees](examples/net_quotes.cobra) | 784,977 | 281,945 |
| [Value a wallet and vault and read Aave](examples/defi_portfolio.cobra) | 1,950,169 | 597,579 |
| [Quote a Uniswap V2 pair](examples/pool_quote.cobra) | 728,045 | 174,938 |
| `sum(range(100))` | 638,093 | 589,781 |

**Source** runs the compiler and interpreter in one call. **Bytecode** skips the on-chain compiler. Compile locally once and send the image with each call. The route, portfolio, split, quote and watchlist examples include the cost of formatting the result with the `Repr` methods. Watchlist costs include the owner and three token addresses in calldata. None of these scripts execute a trade.

Precompiling the swap check saves about 75% of its gas. For `sum(range(100))` it saves about 8% because the interpreter still has to run all 100 iterations.

**The first check-in** used 101,101 gas to write two new fields. The next successful check-in 24 hours later used 66,901 gas because both fields already held nonzero values. At an [effective gas price](https://ethereum.org/developers/docs/gas/) of 1 gwei, the first check-in would cost 0.000101101 ETH.

**Deploying the shared contracts** used **10,551,955 gas** in total. That covers `CobraCompiler` (5,213,286) and `Cobra` (5,338,669). All scripts and callers can reuse that pair. The optional `CobraVaultAdapter` and `CobraTrader` cost 165,550 and 832,074 gas respectively to deploy in separate simulations.

Reproduce the measurements with `make compare`. These runs used Fe 26.7.0 at `38e20cfba` and Anvil 1.7.1 on Osaka. The Makefile builds the four EVM contracts with `-O s` and the native CLI with `-O 2`. [The harness](tests/evm.py) uses local token and market fixtures with fixed replies. Actual costs vary with the contracts, input, state and execution path. [Fork measurements](DEFI.md#fork-measurements) include the swaps themselves.

## Ethereum reference

### Account and token reads

| Read | Result |
| --- | --- |
| `account.balance`, `account.has_code` | Balance in wei and whether the address has nonempty code. Try `msg.sender.balance` or `self.address.has_code`. |
| `block.number`, `block.timestamp`, `chain.id` | Block height, Unix time in seconds and chain ID. |
| `block.basefee`, `block.gaslimit`, `tx.gasprice` | Base fee per gas, block gas limit and effective transaction gas price. Prices are in wei per gas. |
| `erc20.balance_of(token, owner)`, `erc20.total_supply(token)` | Amounts in the token's smallest unit. |
| `erc20.decimals(token)` | Decimal places reported by the token. Some tokens omit this method. |
| `erc20.allowance(token, owner, spender)` | Raw remaining allowance. Use `erc20.approved(token, owner, spender, amount)` to compare the full unsigned allowance, including unlimited approvals. |
| `erc721.balance_of(token, owner)`, `erc721.owner_of(token, id)` | NFT count or the owner address for one token ID. |
| `erc1155.balance_of(token, owner, id)` | Amount held for one token ID. |

Addresses are integers. `address(x)` checks the unsigned 160-bit range and `hex_address(x)` returns the lowercase, zero-padded hex string. Account and token reads check addresses automatically. Use [portfolio.cobra](examples/portfolio.cobra) with `evalRepr` or `executeRepr` to read a list of token balances as a dictionary.

The standard token reads use fixed selectors and `STATICCALL`, including during `commit`. Each read forwards at most 100,000 gas and expects exactly one 32-byte result. Missing code, reverts and malformed replies fail the script with error 22. A token can still report inaccurate data. Numeric results above 2²⁵⁵ − 1 raise overflow. Choose `approved` when you only need a comparison.

Every token method in the table has a fallible `try_` form. For example, `ok, balance = erc20.try_balance_of(token, owner)` gives `(True, 0)` for a successful zero balance. Missing code, a reverted call, an invalid reply or a result above the signed range gives `(False, 0)`. The fallback for `try_approved` is `(False, False)`. Bad input addresses, invalid argument types and the absence of an EVM host still stop execution. Check `ok` before relying on the value.

### Calculate amounts

```python
amount = 0.025 ether
fee = bps(amount, 30)
format_units(amount - fee, 18)
# '0.024925000000000000'
```

- Write `wei`, `gwei` or `ether` after a decimal literal separated by a space. Time units are `second`, `minute`, `hour`, `day` and `week`, with optional plural `s`. Literals compile to integers in wei or seconds. Up to 18 fractional digits are allowed. `1.5 hours` is 5,400 seconds. `0.1 wei` fails because it would require rounding.
- `units('25.50', 6)` returns `25500000`. `format_units(25500000, 6)` returns `'25.500000'`. Both accept 0 through 76 decimal places. Parsing rejects any loss of precision.
- `bps(amount, rate)` and `percent(amount, rate)` round down after multiplying by the rate and dividing by 10,000 or 100 respectively. `muldiv(a, b, d)` rounds down and `muldiv_up(a, b, d)` rounds up. Both keep the full 512-bit product until division. `ceildiv(a, b)` rounds the quotient up. These helpers take nonnegative integers and reject division by zero.

The [DeFi arithmetic reference](DEFI.md#arithmetic) covers token scaling, slippage bounds, price impact, fixed-point math and pool quotes. Try [fees.cobra](examples/fees.cobra) locally with `./out/cobra examples/fees.cobra`.

## Contract interface

`make evm` writes the creation code, runtime and JSON ABI for [CobraCompiler and Cobra](ingots/cobra_evm/src/lib.fe) under `out/evm/`. The interpreter takes the compiler address as its sole constructor argument. It uses a static call for source input. A bytecode call runs entirely in the interpreter.

| Solidity call | Result |
| --- | --- |
| `compile(bytes source)` | A bytecode image as `bytes`. |
| `eval(bytes source)` | `(uint8 kind, int256 value)` for a source program. |
| `execute(bytes image)` | The same result for a bytecode image. |
| `evalRepr(bytes source)` | Python-style display as `bytes` for any value, empty for no result. |
| `executeRepr(bytes image)` | The same display for a bytecode image. |
| `preview(bytes image)` | Scalar result using the caller's saved fields. Discards writes. |
| `commit(bytes image)` | Scalar result using the caller's saved fields. Persists changes on success. |

Each execution method also accepts arguments through a `WithArgs` variant. Append `int256[] args` to the original parameters. The return types and state behavior stay the same.

| Input | Scalar | Display |
| --- | --- | --- |
| Source | `evalWithArgs` | `evalReprWithArgs` |
| Bytecode | `executeWithArgs` | `executeReprWithArgs` |
| Bytecode with saved fields | `previewWithArgs`, `commitWithArgs` | — |

The read-only tuple `msg.args` holds up to 64 signed integers for the current call. Addresses fit in one argument. The original methods and the interactive shell supply `()`. Missing positions raise an index error. The argument count limit applies even if a program never reads `msg.args`. The [ABI tests](tests/evm_host.py) show how to encode both dynamic parameters.

The scalar methods report a type error for a string, list, tuple or dictionary result. Kind 0 means no result, 1 an integer and 2 a boolean encoded as 0 or 1. `CobraError(uint8 code, uint256 at)` reports a zero-based source byte offset for source methods or an instruction index for bytecode methods. [The library](ingots/cobra_lang/src/lib.fe) defines the error codes.

The EVM supplies the immediate caller as `msg.sender` and the interpreter address as `self.address`. Every call starts with fresh variables and collections. The `eval`, `execute` and display methods use temporary, zero-initialized fields. Only `preview`, `commit` and their `WithArgs` variants load saved fields. The interpreter stages changes in memory and writes changed values only after successful execution and scalar result checking. An assertion, malformed image, invalid return type or other failure leaves storage unchanged.

The shared interpreter can query tokens, protocols and adapters and update its own caller-scoped fields. Scripts cannot transfer funds, call arbitrary selectors, change another contract’s state or delegate account authority. The interpreter is nonpayable. The [trader](DEFI.md#trade-policies) has its own ABI, approval and owner. All contracts are experimental and unaudited.

## Account state

[The counter example](examples/counter.cobra) adds the number of nonzero scores in a list to the caller's running total.

Each field belongs to the **immediate EVM caller**. All scripts run by that caller on the same interpreter share a namespace. A forwarding contract is itself the caller. Fields are visible on-chain, and any program the caller commits can change its fields. Only run code you trust against your saved data. A caller can write signed 256-bit integers, including negative values, to fields with identifiers up to 31 ASCII bytes. Strings, lists, tuples, dictionaries and booleans cannot be stored. One bytecode image may reference up to 16 distinct field keys, including in skipped code. This also bounds the shell history until reset.

## Language

| Feature | Examples and behavior |
| --- | --- |
| Values | Signed 256-bit integers, booleans, ASCII strings, lists, tuples and dictionaries. Decimal, hex, binary and octal literals accept underscores. |
| Collections | Immutable values. Use `len`, membership with `in` and `not in`, indexing, and structural equality. Strings, lists and tuples also support `+`, negative indices and slices like `items[::-2]`. |
| Tuples | A comma makes a tuple. Write `()` for an empty tuple, `(x,)` for one item or `return net, fee` for two. A tuple and a list compare unequal even when their elements match. |
| Unpacking | Bind several names at once in assignments, loops, comprehensions and generator expressions. Patterns can nest, as in `for i, (token, amount) in enumerate(rows)`. |
| Dictionaries | Keys can be integers, booleans, strings or tuples of valid keys. Use `quotes[token, venue]` to look up a pair. Iteration yields keys in insertion order. Updating a duplicate key keeps its original position. |
| Dictionary methods | `d.get(key, default)` requires an explicit default and evaluates it on every call. `d.keys()`, `d.values()` and `d.items()` return lists in insertion order. Each item is a `(key, value)` tuple. |
| Logical lines | Expressions inside parentheses, brackets and braces can span lines with blank lines and comments. Function calls and parameter lists allow a trailing comma. |
| Comprehensions | Lists and dictionaries support one `for` clause and an optional `if` filter. Nested expressions have their own loop bindings. |
| Arithmetic | `+ - * // % **`, unary signs, parentheses, right-associative powers. Division floors and remainders take the divisor's sign. |
| Bitwise operations | `&`, `\|`, `^`, `~`, `<<`, `>>` use Python precedence. Right shifts preserve the sign. Negative counts and overflowing left shifts raise errors. |
| Conditions | `if`, `elif`, `else`, `assert`, six comparisons and chains like `low <= price <= high`. |
| Conditional expressions | `a if condition else b` tests the condition once and evaluates only the chosen value. It binds more loosely than `or` and groups from the right. |
| Boolean expressions | `and` and `or` return the selected operand. They and chained comparisons short-circuit. `not` returns a boolean. |
| Bindings | Locals and state fields support assignment and `+=`, `-=`, `*=`, `//=`, `%=`, `**=`, `&=`, `\|=`, `^=`, `<<=`, `>>=`. Blocks use consistent spaces. Comments start with `#`. |
| Loops | `while` and `for i in range(start, stop, step)`. Start and step default to 0 and 1. The stop is exclusive. You can also iterate over strings, lists, tuples and dictionaries. |
| Indexed loops | `for i, item in enumerate(items, start)` works in loops, comprehensions and generator expressions. The optional start defaults to zero. |
| Loop control | `continue` skips to the next iteration. `break` exits the innermost loop. An optional `else` runs when a `for` or `while` loop finishes normally, even after zero iterations. |
| Functions | Top-level `def`, positional parameters, explicit `return`, early returns, bounded recursion and fresh local variables per call. |
| Built-ins | `abs(x)`, `min(a, b, ...)`, `max(a, b, ...)`, and `sum`, `any`, `all` over collections, ranges or generator expressions with an optional filter. |
| State | Named integer fields such as `state.count` start at zero. Functions and top-level code share the same fields. |
| EVM context | `msg.sender` and `self.address` are read-only integers. `msg.args` contains the inputs for this invocation. |

```python
def odd_squares(limit):
    return sum(i * i for i in range(limit) if i % 2)

odd_squares(10)
```

This returns `165`. The generator walks the range once without allocating a list.

In `a, b = b, a`, Cobra evaluates both expressions before writing either name, then assigns from left to right. The swap uses the operand stack and allocates no tuple. Assignments can also target integer fields such as `state.a, state.b`. Each unpacking group takes two or more targets and needs exactly as many values. Patterns can nest up to eight levels. Starred targets are unsupported.

`enumerate` accepts a list, tuple, string, dictionary or range. The index counts items before filtering, even for descending ranges. A single loop variable receives an `(index, item)` tuple. With two targets, Cobra binds each index and item directly without allocating a pair. For example, `[i for i, n in enumerate([0, 9, 0, 5]) if n]` yields `[1, 3]`.

The words `break` and `continue` are reserved. In nested loops they act on the innermost active loop. Once its `else` block starts, that loop has finished.

The last expression statement executed at module level supplies the result. A program without one yields no value. Functions take their inputs explicitly. Each sees its own parameters and local variables, the context, built-ins and functions defined so far. A function that finishes without returning a value reports an error.

This is an experimental subset of Python. Integers have checked bounds. The positive literal limit is 2²⁵⁵ − 1. An expression can also produce −2²⁵⁵. Negative powers and true division are unsupported. A quoted string fits on one line and supports escaped quotes, backslashes, tabs and line breaks. Item assignment, imports, exceptions, classes and arbitrary Python execution are outside this version.

## Develop locally

Cobra is a [Fe workspace](fe.toml) with four ingots. Run `fe tree .` from the repository root to see the dependencies.

| Ingot | Responsibility |
| --- | --- |
| [`cobra_lang`](ingots/cobra_lang/src/lib.fe) | Shared [compiler](ingots/cobra_lang/src/compiler/expressions.fe), [bytecode validation](ingots/cobra_lang/src/vm/image.fe), interpreter and [language tests](ingots/cobra_lang/src/tests.fe) |
| [`cobra`](ingots/cobra/src/lib.fe) | Native command line, [shell](ingots/cobra/src/shell.fe) and [diagnostics](ingots/cobra/src/diagnostics.fe) |
| [`cobra_evm`](ingots/cobra_evm/src/lib.fe) | [Compiler contract](ingots/cobra_evm/src/compiler.fe), interpreter contract, [chain reads](ingots/cobra_evm/src/reads.fe) and [contract tests](ingots/cobra_evm/src/tests.fe) |
| [`cobra_defi`](ingots/cobra_defi/src/lib.fe) | Optional [ERC-4626 adapter](ingots/cobra_defi/src/vault.fe) and [owner-controlled trader](ingots/cobra_defi/src/trader.fe) |

`make` builds both hosts and the optional contracts. `make evm` builds just the shared contracts and `make defi` builds the adapter and trader. `make check` checks the workspace on both backends. Run `make test` for native and EVM tests or `make compare` to compare results and gas on Anvil.

The native CLI lets you try scripts in a shell, test them and compile bytecode for the EVM. It uses zero for both `msg.sender` and `self.address`. You can compile a script containing chain reads offline. Executing a block, transaction, balance, code, token or protocol read in the CLI raises `ContextError`. Use the EVM to supply these values.

Build the CLI with Fe's native Cranelift backend.

```sh
make native
./out/cobra -c 'sum(range(100))'
./out/cobra examples/factorial.cobra
./out/cobra compile examples/squares.cobra out/squares.cob
./out/cobra run out/squares.cob
```

The first two commands after the build print `4950` and `3628800`. The final command prints `165`. You can also pass the contents of `out/squares.cob` to the contract’s `execute(bytes)` method. Compiling creates a new file and refuses to overwrite an existing one. Use `-` for a source or bytecode file on standard input.

Pass script arguments after `--` when running a file, an expression or precompiled bytecode. The CLI accepts signed decimal integers and nonnegative hex integers, including addresses. The following calls print `51` and `(500, 25)`.

```sh
./out/cobra -c 'sum(msg.args)' -- 42 -7 0x10
./out/cobra -c 'msg.args' -- 500 25
```

Run `./out/cobra` for an interactive session. Close the last delimiter to finish a multiline expression. Finish an indented block with a blank line.

```pycon
>>> def square(x):
...     return x * x
...
>>> n = 9
>>> square(n)
81
>>> 0 < n <= 10
True
>>> 7 // 0
line 1, column 3
    7 // 0
      ^
ZeroDivisionError: integer division or modulo by zero
>>> square(n)
81
```

Try `./out/cobra examples/scores.cobra` for a complete example with collections.

```python
scores = {'Ada': [7, 9, 8], 'Lin': [4, 8, 7], 'Sol': [10, 10, 9]}
totals = {name: sum(scores[name]) for name in scores}
[name for name in totals if totals[name] >= 24]
# ['Ada', 'Sol']
```

The shell keeps definitions, variables and state fields. Each submission recompiles the bounded source history to preserve name bindings and executes only the new statements. An error discards the entire submission, including any changes made before the error. Use `.reset` for a fresh session or `.quit` to leave. Running a file, `-c` or `run` starts fresh each time.

## Implementation and limits

[The lexer](ingots/cobra_lang/src/lexer.fe) produces indentation tokens. [The compiler](ingots/cobra_lang/src/compiler.fe) parses expressions by precedence and emits bytecode with a separate source map. [The VM](ingots/cobra_lang/src/vm.fe) checks the image layout and all instruction operands before execution. Stack depth, local initialization, frame boundaries and instruction budget are checked as execution proceeds.

The lexer packs short names into Fe's `String<31>` so the compiler can match keywords, units and built-ins directly. Local variables and functions still use their full source text for name lookup.

`make evm` writes per-function size reports to `out/evm/CobraCompiler.sizes.txt` and `out/evm/Cobra.sizes.txt`. With the [build settings above](#gas-usage), the compiler runtime uses 23,864 of 24,576 bytes and the interpreter uses 24,334. `make compare` checks the limit for each contract.

The [operator table](ingots/cobra_lang/src/compiler/operators.fe) defines each infix operator's precedence and opcode in one Fe `match`. Fe evaluates that function at build time to produce seven lookup words and a bit mask for chained comparisons. Augmented assignments such as `+=` carry the corresponding binary opcode with precedence zero, which ends an expression. The parser can tell whether the next token continues a chain like `low <= price < high` with one bit test. The `infix_lookup` test checks every possible token byte against the original function.

At build time, Fe's `Reflect` capability reads the [token message declarations](ingots/cobra_lang/src/ethereum.fe). For example, `ownerOf(uint256)` takes a token ID and returns an address. Cobra adds the target contract as the first argument, so `erc721.owner_of(token, id)` takes two inputs. The VM checks that the token address and the reply fit in 160 bits while allowing a wider ID. Fe packs these rules and the other built-in argument counts into two 256-bit constants shared by the compiler and VM. A flag in each entry tells the VM whether the operation supports `try_`. The [EVM host](ingots/cobra_evm/src/reads.fe) returns a byte buffer for single and multiword reads. The [market decoders](ingots/cobra_lang/src/ethereum/markets.fe) check the fields before exposing tuples. Reflection runs only when building Cobra.

A v1 image begins with the bytes `43 42 01` in hex, then a one-byte constant count, that many 32-byte words and a sequence of three-byte instructions. Each instruction has a one-byte [opcode](ingots/cobra_lang/src/op.fe) and a big-endian unsigned 16-bit operand. Jumps use absolute instruction indices. Numbers use big-endian words. A string starts with a one-byte length and occupies whole words. A source field key is one word containing its length byte, identifier and zero padding. Raw bytecode may use any 32-byte key in the caller’s namespace. Source evaluation carries a separate mapping from instruction indices to source offsets. The `BUILTIN` opcode takes a fixed-arity [operation number](ingots/cobra_lang/src/ethereum.fe). Earlier v1 images still run on this interpreter. The six bitwise opcodes follow `BUILTIN`. The next three opcodes take an item count. `UNPACK` and `REVERSE` accept 2 through 64, and `TUPLE` accepts 0 through 64. The four dictionary methods and `ARGS` use zero operands. `TRY_READ` takes a token, market or adapter read operation number and shares the corresponding `BUILTIN` signature. Older interpreters reject images that use unsupported opcodes. This format can change before a stable release.

The limits are 4,096 source bytes, 2,048 instructions, 255 constant words, 64 slots per frame, 64 live operand values, 16 nested function calls and 10,000 executed instructions per CLI submission or contract call. Compiler-generated temporaries share the slots. Dictionary method results count toward the heap limits. The immutable heap holds up to 512 objects and 4,096 elements, counting each dictionary entry twice and each string byte once. A value can be at most eight objects deep with an expanded size of 2,048 nodes including repeated references. A string literal holds up to 255 decoded bytes. The shell shares these limits across successful submissions until `.reset`. The parser also bounds block and expression nesting. The instruction budget is independent of EVM gas. A transaction can exhaust gas sooner.

## Verification

- `make test` runs formatting, Fe checks and native and EVM tests at O0 and O2. The Fe EVM tests check persistence, caller isolation, preview and rollback in a local test VM. The command also runs [CPython comparisons](tests/differential.py), shell rollback checks and malformed-image cases using Python 3.
- `make compare` requires Python 3 and Anvil with Osaka, `debug_traceCall` and `eth_simulateV1` support. Set `ANVIL=/path/to/anvil` to select the executable. [The harness](tests/evm.py) compares native and EVM bytecode, checks results and error locations, and prints [gas usage](#gas-usage). It simulates deployment and calls on a private Anvil instance, including three blocks of check-ins. It broadcasts no transactions.
- `make fork` runs the optional [Ethereum fork tests](tests/mainnet.py) with `FORK_RPC_URL` set to an archive endpoint. These check the block hash, real protocol reads and simulated one- and two-hop trades. No private key is required.

## Logo

The iron cobra is a nod to Fe. Download the [scalable logo](assets/cobra.svg),
[transparent PNG](assets/cobra-transparent.png) or [original artwork](assets/cobra.png).
The [logo files](assets/README.md) also include an avatar, browser icons, light
and dark headers, and a social preview.

## License

Cobra is licensed under [Apache-2.0](LICENSE).
