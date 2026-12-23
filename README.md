# Cobra

Cobra is a small Python-like language written in Fe. Its compiler and bytecode interpreter run both on a native host and inside an EVM contract. The contract can evaluate source directly, compile it to portable bytecode, or execute bytecode produced on another machine.

```python
def odd_squares(limit):
    return sum(i * i for i in range(limit) if i % 2)

odd_squares(10)
```

This returns `165`. The generator walks the range once without allocating a list.

## Try it

Use Fe with the native Cranelift backend. The initial development build used Fe 26.7.0 at `38e20cfba`. The Makefile selects the adjacent development build when present, otherwise `fe` on PATH. Set `FE=/path/to/fe` to choose an executable.

```sh
make
./out/cobra -c 'sum(range(100))'
./out/cobra examples/factorial.cobra
./out/cobra compile examples/squares.cobra out/squares.cob
./out/cobra run out/squares.cob
```

The first two commands after the build print `4950` and `3628800`. The final command prints `165`. Compiling creates a new file and refuses to overwrite an existing one. Use `-` for a source or bytecode file on standard input.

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

The shell keeps definitions and variables. Each submission recompiles the bounded source history to preserve name bindings and executes only the new statements. An error discards the entire submission, including any changes made before the error. Use `.reset` for a fresh session or `.quit` to leave.

## Language

| Feature | Examples and behavior |
| --- | --- |
| Values | Signed 256-bit integers and booleans. Decimal, hex, binary and octal literals accept underscores. |
| Arithmetic | `+ - * // % **`, unary signs, parentheses, right-associative powers. Division floors and remainders take the divisor's sign. |
| Conditions | `if`, `elif`, `else`, `assert`, six comparisons and chains like `low <= price <= high`. |
| Boolean expressions | `and` and `or` return the selected operand. They and chained comparisons short-circuit. `not` returns a boolean. |
| Bindings | Assignment and `+=`, `-=`, `*=`. Blocks use consistent spaces. Comments start with `#`. |
| Loops | `while` and `for i in range(start, stop, step)`. Start and step default to 0 and 1. The stop is exclusive. |
| Functions | Top-level `def`, positional parameters, explicit `return`, early returns, bounded recursion and fresh local variables per call. |
| Built-ins | `abs(x)`, `min(a, b, ...)`, `max(a, b, ...)`, and `sum`, `any`, `all` over ranges or generator expressions with an optional filter. |
| Host context | `msg.sender` and `self.address` are read-only integers. The native CLI uses zero for both. |

The last expression statement executed at module level supplies the result. A program without one yields no value. Functions take their inputs explicitly. Each sees its own parameters and local variables, the context, built-ins and functions defined so far. A function that finishes without returning a value reports an error.

This is an experimental subset of Python. Integers have checked bounds. The positive literal limit is 2²⁵⁵ − 1. An expression can also produce −2²⁵⁵. Negative powers and true division are unsupported. Strings, general collections, imports, exceptions, classes and arbitrary Python execution are outside this version.

## Contract interface

`make evm` writes the creation code, runtime and JSON ABI for [Cobra](src/chain.fe) under `out/evm/`.

| Solidity call | Result |
| --- | --- |
| `compile(bytes source)` | A bytecode image as `bytes`. |
| `eval(bytes source)` | `(uint8 kind, int256 value)` for a source program. |
| `execute(bytes image)` | The same result for a bytecode image. |

Kind 0 means no result, 1 an integer and 2 a boolean encoded as 0 or 1. `CobraError(uint8 code, uint256 at)` reports a zero-based source byte offset for compile/eval or an instruction index for execute. [The library](src/lib.fe) defines the error codes.

The contract obtains both addresses from the EVM. Every call starts with a fresh environment. There is no persistent on-chain state, authority to move funds, external-call opcode or account delegation. The [allowance example](examples/allowance.cobra) returns a policy decision only. This interpreter has not been audited.

## Implementation and limits

[The lexer](src/lexer.fe) produces indentation tokens. [The compiler](src/compiler.fe) parses expressions by precedence and emits bytecode with a separate source map. [The VM](src/vm.fe) checks the image layout and all instruction operands before execution. Stack depth, local initialization, frame boundaries and instruction budget are checked as execution proceeds.

A v1 image begins with the bytes `43 42 01` in hex, then a one-byte constant count, that many 32-byte big-endian integers and a sequence of three-byte instructions. Each instruction has a one-byte [opcode](src/op.fe) and a big-endian unsigned 16-bit operand. Jumps use absolute instruction indices. The source map stays with the compiler. This format can change before a stable release.

The initial limits are 4,096 source bytes, 2,048 instructions, 255 pooled constants, 64 slots per frame, 64 live operand values, 16 nested function calls and 10,000 executed instructions per CLI submission or contract call. Compiler-generated temporaries share the slots. The parser also bounds block and expression nesting. The instruction budget is independent of EVM gas. A transaction can exhaust gas sooner.

## Verification

- `make test` runs formatting, Fe checks and native and EVM tests at O0 and O2. It also runs [CPython comparisons](tests/differential.py), shell rollback checks and malformed-image cases using Python 3.
- `make compare` requires Python 3 and Anvil with Osaka support. To select the executable, set `ANVIL=/path/to/anvil`. [The harness](tests/evm.py) starts its own loopback-only Anvil with mining disabled and uses per-call code overrides. It checks exact image bytes, return values, caller identity and custom errors, then prints local gas estimates. It sends no transactions.
