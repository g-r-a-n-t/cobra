<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cobra-dark.svg">
    <img src="assets/cobra-light.svg" width="424" alt="Cobra">
  </picture>
</h1>

Cobra is a Python-like scripting language for the Ethereum Virtual Machine (EVM). Its compiler and interpreter are smart contracts written in Fe. You can evaluate a script on-chain with `eval` or compile it once and reuse its Cobra bytecode across calls.

You can [check a token allowance](#check-a-token-allowance), [calculate fees](#calculate-amounts) or save state between calls. For example, [this script](examples/counter.cobra) counts nonzero scores and adds the result to the caller's running total.

```python
scores = [0, 5, 8, 0, 3]
state.active += sum(1 for score in scores if score)
state.active
```

Pass the script to `compile`, then use the returned bytes as `image`. Each caller starts at zero. `preview` shows what the new total would be. `commit` saves it.

| Caller | Contract call | Integer result | Caller's saved `state.active` |
| --- | --- | ---: | ---: |
| Alice | `preview(image)` | 3 | 0 |
| Alice | `commit(image)` | 3 | 3 |
| Alice | `commit(image)` | 6 | 6 |
| Bob | `commit(image)` | 3 | 3 |

## Try it on a local EVM

With Fe on your `PATH`, build the contracts and try two tests in Fe's local EVM. The first checks persistence, caller isolation and rollback. The second reads a sample token contract and records the sum of two balances.

```sh
make evm
fe test -O 2 --filter account_state .
fe test -O 2 --filter token_queries .
```

Tested with Fe 26.7.0 at `38e20cfba`. The Makefile prefers the adjacent development build when present. Set `FE=/path/to/fe` to choose the compiler for `make`.

## Ethereum scripts

### Check a token allowance

[check_allowance.cobra](examples/check_allowance.cobra) checks whether the caller has approved a spender for at least 25.50 tokens.

```python
token = 0x1001
spender = 0x1003
amount = units("25.50", erc20.decimals(token))
erc20.approved(token, msg.sender, spender, amount)
```

Replace the example addresses with the token and spender on your chain. Use `eval` for a one-off query or `compile` followed by `execute` to repeat it. Each execution reads the current allowance. The script never grants an approval.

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

Token reads use fixed selectors and `STATICCALL`, including during `commit`. Each read forwards at most 100,000 gas and expects exactly one 32-byte result. Missing code, reverts and malformed replies fail the script with error 22. A token can still report inaccurate data. Numeric results above 2²⁵⁵ − 1 raise overflow. Choose `approved` when you only need a comparison.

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

Try [fees.cobra](examples/fees.cobra) locally with `./out/cobra examples/fees.cobra`. For a stateful example, [check_in.cobra](examples/check_in.cobra) uses `block.timestamp` and `1 day` to space a caller's successful check-ins at least 24 hours apart.

## Contract interface

`make evm` writes the creation code, runtime and JSON ABI for [CobraCompiler and Cobra](src/chain.fe) under `out/evm/`. The interpreter takes the compiler address as its sole constructor argument. It uses a static call for source input. A bytecode call runs entirely in the interpreter.

| Solidity call | Result |
| --- | --- |
| `compile(bytes source)` | A bytecode image as `bytes`. |
| `eval(bytes source)` | `(uint8 kind, int256 value)` for a source program. |
| `execute(bytes image)` | The same result for a bytecode image. |
| `evalRepr(bytes source)` | Python-style display as `bytes` for any value, empty for no result. |
| `executeRepr(bytes image)` | The same display for a bytecode image. |
| `preview(bytes image)` | Scalar result using the caller's saved fields. Discards writes. |
| `commit(bytes image)` | Scalar result using the caller's saved fields. Persists changes on success. |

The scalar methods report a type error for a string, list or dictionary result. Kind 0 means no result, 1 an integer and 2 a boolean encoded as 0 or 1. `CobraError(uint8 code, uint256 at)` reports a zero-based source byte offset for source methods or an instruction index for bytecode methods. [The library](src/lib.fe) defines the error codes.

The EVM supplies the immediate caller as `msg.sender` and the interpreter address as `self.address`. Every call starts with fresh variables and collections. The `eval`, `execute` and display methods use temporary, zero-initialized fields. Only `preview` and `commit` load saved fields. The interpreter stages changes in memory and writes changed values only after successful execution and scalar result checking. An assertion, malformed image, invalid return type or other failure leaves storage unchanged.

Cobra can query tokens and update its own caller-scoped fields. Scripts cannot transfer funds, call arbitrary selectors, change another contract’s state or delegate account authority. The interpreter is nonpayable. This interpreter has not been audited.

## Account state

Each field belongs to the **immediate EVM caller**. All scripts run by that caller on the same interpreter share a namespace. A forwarding contract is itself the caller. Fields are visible on-chain, and any program the caller commits can change its fields. Only run code you trust against your saved data. A caller can write signed 256-bit integers, including negative values, to fields with identifiers up to 31 ASCII bytes. Strings, lists, dictionaries and booleans cannot be stored. One bytecode image may reference up to 16 distinct field keys, including in skipped code. This also bounds the shell history until reset.

## Language

| Feature | Examples and behavior |
| --- | --- |
| Values | Signed 256-bit integers, booleans, ASCII strings, lists and dictionaries. Decimal, hex, binary and octal literals accept underscores. |
| Collections | Immutable values. Use `len`, membership with `in` and `not in`, indexing, and structural equality. Strings and lists also support `+`, negative indices and slices like `items[::-2]`. |
| Dictionaries | Integer, boolean or string keys. Iteration yields keys in insertion order. Updating a duplicate key keeps its original position. |
| Comprehensions | Lists and dictionaries support one `for` clause and an optional `if` filter. Nested expressions have their own loop bindings. |
| Arithmetic | `+ - * // % **`, unary signs, parentheses, right-associative powers. Division floors and remainders take the divisor's sign. |
| Conditions | `if`, `elif`, `else`, `assert`, six comparisons and chains like `low <= price <= high`. |
| Boolean expressions | `and` and `or` return the selected operand. They and chained comparisons short-circuit. `not` returns a boolean. |
| Bindings | Assignment and `+=`, `-=`, `*=`. Blocks use consistent spaces. Comments start with `#`. |
| Loops | `while` and `for i in range(start, stop, step)`. Start and step default to 0 and 1. The stop is exclusive. You can also iterate over strings, lists and dictionaries. |
| Functions | Top-level `def`, positional parameters, explicit `return`, early returns, bounded recursion and fresh local variables per call. |
| Built-ins | `abs(x)`, `min(a, b, ...)`, `max(a, b, ...)`, and `sum`, `any`, `all` over collections, ranges or generator expressions with an optional filter. |
| State | Named integer fields such as `state.count` start at zero. Functions and top-level code share the same fields. |
| EVM context | `msg.sender` and `self.address` are read-only integers. |

```python
def odd_squares(limit):
    return sum(i * i for i in range(limit) if i % 2)

odd_squares(10)
```

This returns `165`. The generator walks the range once without allocating a list.

The last expression statement executed at module level supplies the result. A program without one yields no value. Functions take their inputs explicitly. Each sees its own parameters and local variables, the context, built-ins and functions defined so far. A function that finishes without returning a value reports an error.

This is an experimental subset of Python. Integers have checked bounds. The positive literal limit is 2²⁵⁵ − 1. An expression can also produce −2²⁵⁵. Negative powers and true division are unsupported. A quoted string fits on one line and supports escaped quotes, backslashes, tabs and line breaks. Item assignment, imports, exceptions, classes and arbitrary Python execution are outside this version.

## Develop locally

The native CLI lets you try scripts in a shell, test them and compile bytecode for the EVM. It uses zero for both `msg.sender` and `self.address`. You can compile a script containing chain reads offline. Executing a block, transaction, balance, code or token read locally raises `ContextError`. Use the EVM to supply these values.

Build the CLI with Fe's native Cranelift backend.

```sh
make native
./out/cobra -c 'sum(range(100))'
./out/cobra examples/factorial.cobra
./out/cobra compile examples/squares.cobra out/squares.cob
./out/cobra run out/squares.cob
```

The first two commands after the build print `4950` and `3628800`. The final command prints `165`. You can also pass the contents of `out/squares.cob` to the contract’s `execute(bytes)` method. Compiling creates a new file and refuses to overwrite an existing one. Use `-` for a source or bytecode file on standard input.

Run `./out/cobra` for an interactive session. Finish an indented block with a blank line.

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

[The lexer](src/lexer.fe) produces indentation tokens. [The compiler](src/compiler.fe) parses expressions by precedence and emits bytecode with a separate source map. [The VM](src/vm.fe) checks the image layout and all instruction operands before execution. Stack depth, local initialization, frame boundaries and instruction budget are checked as execution proceeds.

A v1 image begins with the bytes `43 42 01` in hex, then a one-byte constant count, that many 32-byte words and a sequence of three-byte instructions. Each instruction has a one-byte [opcode](src/op.fe) and a big-endian unsigned 16-bit operand. Jumps use absolute instruction indices. Numbers use big-endian words. A string starts with a one-byte length and occupies whole words. A source field key is one word containing its length byte, identifier and zero padding. Raw bytecode may use any 32-byte key in the caller’s namespace. Source evaluation carries a separate mapping from instruction indices to source offsets. The `BUILTIN` opcode takes a fixed-arity [operation number](src/ethereum.fe). Earlier v1 images still run on this interpreter. Older interpreters reject images with the new opcode. This format can change before a stable release.

The initial limits are 4,096 source bytes, 2,048 instructions, 255 constant words, 64 slots per frame, 64 live operand values, 16 nested function calls and 10,000 executed instructions per CLI submission or contract call. Compiler-generated temporaries share the slots. The immutable heap holds up to 512 objects and 4,096 elements, counting each dictionary entry twice and each string byte once. A value can be at most eight objects deep with an expanded size of 2,048 nodes including repeated references. A string literal holds up to 255 decoded bytes. The shell shares these limits across successful submissions until `.reset`. The parser also bounds block and expression nesting. The instruction budget is independent of EVM gas. A transaction can exhaust gas sooner.

## Verification

- `make test` runs formatting, Fe checks and native and EVM tests at O0 and O2. The Fe EVM tests check persistence, caller isolation, preview and rollback in a local test VM. The command also runs [CPython comparisons](tests/differential.py), shell rollback checks and malformed-image cases using Python 3.
- `make compare` requires Python 3 and Anvil with Osaka support. To select the executable, set `ANVIL=/path/to/anvil`. [The harness](tests/evm.py) runs a local Anvil instance, mines one empty block and uses per-call overrides for account balances and token fixtures. It checks bytecode, results, block context, read-only token calls and errors, then prints gas estimates for compiling, evaluating source and running bytecode. The estimates include transaction overhead. Real tokens can use different amounts of gas. The harness sends no transactions.

## Logo

The iron cobra is a nod to Fe. Download the [scalable logo](assets/cobra.svg),
[transparent PNG](assets/cobra-transparent.png) or [original artwork](assets/cobra.png).
The [logo files](assets/README.md) also include an avatar, browser icons, light
and dark headers, and a social preview.

## License

Cobra is licensed under [Apache-2.0](LICENSE).
