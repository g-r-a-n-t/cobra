[Cobra](../README.md) / [Documentation](README.md)

# The Cobra language

A script is a single file. The examples on this page are independent programs. The last comment in each shows its result. Paste a block into the [shell](development.md#interactive-shell) or pass the text to [`evalRepr`](rpc.md).

The [execution mode](modes.md) determines what a script can read, what it can change and whose address it uses. The [current contracts](modes.md#available-today) each support a different set of operations.

[Layout](#layout-and-results) · [Values](#values) · [Math](#arithmetic) · [Conditions](#conditions) · [Collections](#collections) · [Unpacking](#unpacking) · [Loops](#loops) · [Comprehensions](#comprehensions) · [Functions](#functions) · [Built-ins](#built-ins) · [Python differences](#coming-from-python)

## Layout and results

Use spaces for indentation. Start a block on the line after `:`. A `#` begins a comment outside a string. Grouping with `()`, `[]` and `{}` lets an expression span lines, including blank lines and comments. Cobra accepts trailing commas in calls and parameter lists.

```python
prices = [
    199,  # first venue
    210,
    206,
]
best = max(prices[0], prices[1], prices[2])
best
# => 210
```

The last expression statement executed at top level supplies the result, including one inside a branch. A script containing only assignments produces no result. Use `return` inside a function. There is no `print` call.

```python
balance = 75
if balance >= 100:
    'funded'
else:
    100 - balance
# => 25
```

Names are case-sensitive. Use letters, digits and underscores, starting with a letter or underscore. Assignment binds a local name. Reading an uninitialized name fails. A local binding lasts for one invocation. See [saved fields](contracts.md#saved-fields) for values shared across transactions.

## Values

| Value | Examples | Notes |
| --- | --- | --- |
| Integer | `42`, `-7`, `0xFF`, `0b1010`, `0o17`, `1_000` | Checked, signed 256-bit |
| Boolean | `True`, `False` | Also behaves as 1 or 0 in ordinary arithmetic |
| String | `'DAI'`, `"pool"` | Single-line ASCII literals with escapes |
| Bytes | `bytes.from_hex('0xa9059cbb')` | Binary data for [raw calls](raw-calls.md); up to 1,024 bytes per call |
| List | `[10, 20]`, `[]` | Ordered, indexed from zero |
| Tuple | `(10, 20)`, `(10,)`, `()` | The comma makes a tuple |
| Dictionary | `{'DAI': 18, 'USDC': 6}`, `{}` | Keys keep insertion order |

All collections are immutable. Build a new value and rebind the name. An earlier binding still refers to the original value.

```python
path = ['WETH', 'DAI']
original = path
path = path + ['USDC']
original, path
# => (['WETH', 'DAI'], ['WETH', 'DAI', 'USDC'])
```

Use single or double quotes. Escape a quote, backslash, newline or tab with `\'`, `\"`, `\\`, `\n` or `\t`. A string index returns a one-character string.

```python
symbol = 'sDAI'
symbol[0], symbol[1:], 'DAI' in symbol, 'w' + 'ETH'
# => ('s', 'DAI', True, 'wETH')
```

## Arithmetic

The integer range is −2²⁵⁵ through 2²⁵⁵ − 1. A positive literal must fit before unary negation, so write `-2**254 * 2` for the minimum value. Overflow stops execution. Use `//` for floor division. The remainder takes the divisor's sign. Negative exponents and `/` are unsupported.

```python
-7 // 3, -7 % 3, 7 // -3, 7 % -3
# => (-3, 2, -3, -2)
```

A unit turns a decimal literal into an exact integer. Bare fractional numbers are unsupported. Use [token units](ethereum.md#calculate-amounts) for assets with a different number of decimal places.

```python
0.125 ether, 1.5 hours, 2 gwei, units('12.50', 6)
# => (125000000000000000, 5400, 2000000000, 12500000)
```

`muldiv(a, b, d)` and `muldiv_up(a, b, d)` retain the full product until division. They accept nonnegative integers and round down or up. For example, the intermediate product below would overflow a normal multiplication.

```python
muldiv(2**200, 2**100, 2**250), muldiv_up(10, 2, 3)
# => (1125899906842624, 7)
```

### Operators

Rows run from tightest to loosest binding. Parentheses make the intended order explicit.

| Operators | Meaning |
| --- | --- |
| `x[i]`, `x[a:b:c]`, `f(x)`, `x.name` | Index, slice, call or supported property |
| `**` | Power, right associative |
| `+x`, `-x`, `~x` | Unary sign and bitwise complement |
| `*`, `//`, `%` | Multiply, floor divide and remainder |
| `+`, `-` | Add, concatenate like sequences or subtract |
| `<<`, `>>` | Shift left or right |
| `&` | Bitwise AND |
| `^` | Bitwise XOR |
| `\|` | Bitwise OR |
| `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not in` | Comparisons and membership, including chains |
| `not` | Logical negation |
| `and` | Short-circuit conjunction |
| `or` | Short-circuit disjunction |
| `a if condition else b` | Conditional expression, right associative |

```python
-2**2, (-2)**2, 2**3**2
# => (-4, 4, 512)
```

An augmented assignment updates a name or integer field. The forms are `+=`, `-=`, `*=`, `//=`, `%=`, `**=`, `&=`, `|=`, `^=`, `<<=` and `>>=`. Right shifts preserve the sign. A negative shift count or overflowing left shift raises an error.

```python
flags = 0
flags |= 1 << 3
flags |= 1 << 5
flags, flags & (1 << 3) != 0, flags >> 4
# => (40, True, 2)
```

## Conditions

Zero, `False` and empty collections or strings are false in conditions. `and` and `or` return the selected operand. `not` always returns a boolean. A conditional expression evaluates only its chosen branch.

```python
balance = 0
rate = 100 // balance if balance else 0
rate, [] or 'empty', 3 and 7, not {}
# => (0, 'empty', 7, True)
```

Comparisons can chain. Cobra evaluates the middle expression once and stops on the first false comparison. An unsuccessful `assert` ends the call with [error 11](errors.md#execution). Any pending state writes are discarded.

```python
low, high = 950, 1_050
assert low <= high
price = 1_060
if low <= price <= high:
    'hold'
elif price > high:
    'above'
else:
    'below'
# => 'above'
```

## Collections

### Sequences and slices

Lists, tuples and strings support negative indexing. In `items[start:stop:step]` the stop is exclusive. Omitted endpoints follow the direction of the step. Out-of-range slices are clipped. A single invalid index and a zero step are errors.

```python
samples = [11, 14, 12, 19, 17]
samples[-1], samples[1:4], samples[::2], samples[::-1]
# => (17, [14, 12, 19], [11, 12, 17], [17, 19, 12, 14, 11])
```

Equality compares contents. A list and a tuple are distinct even when their elements match. Membership checks elements of a sequence, substrings of a string or keys of a dictionary.

```python
(7,), (7), [7] == (7,), (1, 2) + (3,), 7 in [1, 7]
# => ((7,), 7, False, (1, 2, 3), True)
```

### Dictionaries

Keys can be integers, booleans, strings or tuples of valid keys. Later values replace earlier values for the same key while keeping its original position. `True` and `1` compare equal and address the same entry.

```python
fees = {'pair': 30, 'vault': 5, 'pair': 25}
fees.keys(), fees.values(), fees.items()
# => (['pair', 'vault'], [25, 5], [('pair', 25), ('vault', 5)])
```

`d[key]` raises error 17 for a missing key. `d.get(key, default)` requires a default and evaluates it even on a hit. Use a conditional expression for expensive or fallible fallbacks. The three methods above return lists.

```python
quotes = {('A', 'DAI'): 991, ('B', 'DAI'): 995}
quotes['B', 'DAI'], quotes.get(('C', 'DAI'), 0)
# => (995, 0)
```

## Unpacking

Bind several names at once. In a swap Cobra evaluates both right-hand expressions before writing either name, then assigns left to right. A direct swap uses the operand stack and avoids allocating a tuple.

```python
x, y = 1, 2
x, y = y, x
venue, (gross, fee) = 'A', (x * 500, y * 3)
venue, gross - fee
# => ('A', 997)
```

Each unpacking group needs at least two targets and an exact match in length. Patterns can nest up to eight levels and can target fields such as `state.a, state.b`. Starred targets are unsupported. Use slicing for a variable-length tail, as in `owner, tokens = msg.args[0], msg.args[1:]`.

## Loops

Use `for` over a list, tuple, string, dictionary or `range`. A dictionary yields keys. `range(stop)` begins at zero, `range(start, stop)` begins at `start` and `range(start, stop, step)` also sets the stride. The stop is exclusive. A negative step counts down.

```python
total = 0
for n in range(10, 0, -2):
    total += n
total
# => 30
```

`enumerate(items, start)` supplies the index and value. The default start is zero. Indices count items before filtering. With two targets Cobra can bind the parts without allocating a tuple.

```python
rows = [('DAI', 0), ('USDC', 13), ('WETH', 2)]
[(i, name) for i, (name, amount) in enumerate(rows, 1) if amount]
# => [(2, 'USDC'), (3, 'WETH')]
```

`continue` skips to the next iteration. `break` exits the innermost active loop. A loop's `else` runs if the loop finishes without a `break`, including when there were no iterations.

```python
for name, amount in [('A', 0), ('B', 91), ('C', 102)]:
    if not amount:
        continue
    if amount >= 100:
        break
else:
    name = 'none'
name
# => 'C'
```

Use `while` for a changing stopping condition. Every run has an [instruction budget](errors.md#resource-limits), including iterations inside functions.

```python
a, b = 84, 30
while b:
    a, b = b, a % b
a
# => 6
```

## Comprehensions

Build a list or dictionary using one `for` clause and an optional `if`. Each comprehension has its own loop bindings. They do not replace an outer local of the same name.

```python
amounts = {'A': 3, 'B': 0, 'C': 7}
doubled = {key: n * 2 for key, n in amounts.items() if n}
[key for key in doubled if doubled[key] > 10]
# => ['C']
```

Use a generator directly inside `sum`, `any` or `all` to avoid building an intermediate list. `any` and `all` can stop early. Here `any` finishes before dividing by zero.

```python
total = sum(n * n for n in range(10) if n % 2)
found = any(10 // n > 2 for n in [2, 0])
total, found
# => (165, True)
```

## Functions

Define functions at the top level with `def`. Pass arguments by position. Each invocation gets fresh locals and needs an explicit return on every path it takes. Functions can call themselves and functions defined earlier. They see their parameters, local bindings, built-ins, context, shared state and module-level values. A module value is read when the function runs, so its binding can appear after the function definition. A name assigned anywhere in the function is local throughout that function.

```python
def after_fee(gross, rate):
    if gross == 0:
        return 0, 0
    fee = bps(gross, rate)
    return gross - fee, fee

net, charged = after_fee(10_000, 30)
net, charged
# => (9970, 30)
```

Recursion uses one of 16 nested call slots per call. A loop usually gives more room for large inputs.

```python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

factorial(6)
# => 720
```

## Built-ins

| Call | Result |
| --- | --- |
| `abs(n)` | Absolute value, checked for overflow |
| `min(a, b, …)`, `max(a, b, …)` | Smallest or largest of at least two positional numbers |
| `len(x)` | String length or number of elements or dictionary entries |
| `sum(items)` | Sum, starting at zero |
| `any(items)`, `all(items)` | Whether any or every item is truthy |
| [Address and unit helpers](ethereum.md) | `address`, `hex_address`, `units`, `format_units` and account reads |
| [Ratios](ethereum.md#calculate-amounts) | `bps`, `percent`, `ceildiv`, `muldiv`, `muldiv_up` |
| [Financial arithmetic](defi.md#arithmetic) | `scale`, `scale_up`, `min_out`, `max_in`, `price_impact`, `wad_mul`, `wad_div`, `ray_mul`, `ray_div`, `sqrt`, `clamp` |
| [Markets](defi.md#read-protocol-data) | `erc4626`, `chainlink`, `uniswap_v2`, `uniswap_v3`, `aave` and `adapter` |

```python
sum([]), any([]), all([]), max(5, -3, 4), abs(-7)
# => (0, False, True, 5, 7)
```

## Coming from Python

| If you normally write… | Use this in Cobra |
| --- | --- |
| `print(answer)` | Put `answer` on its own line. Select a `Repr` method for collections |
| `amount / count` | `amount // count`, `ceildiv` or `muldiv` with explicit rounding |
| `0.025` for a currency amount | `0.025 ether` or `units('0.025', decimals)` |
| `items.append(x)` | `items = items + [x]` for small lists, or build a comprehension once |
| `min(items)` | `min(a, b)` or an explicit loop over the list |
| `r = range(10)` | Use `range` and `enumerate` in an iteration or reduction |
| `try / except` for a missing token | Use a [fallible protocol read](defi.md#handling-failures) and check the success flag |

Scripts have no imports, classes, exceptions, filesystem, networking or arbitrary Python execution. External data comes from the [EVM context and built-in reads](ethereum.md) or [raw calls](raw-calls.md). On the EVM, ordinary variables last for one run. To keep an integer across transactions, use [saved fields](contracts.md#saved-fields) on your own `Cobra` deployment. The playground discards fields after each run.
