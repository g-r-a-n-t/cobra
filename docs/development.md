[Cobra](../README.md) / [Documentation](README.md)

# Local development

Run commands from the repository root. The shared interpreter uses immutable contract fields. The tested compiler is Fe 26.7.0 at [`11b586032`](https://github.com/argotorg/fe/commit/11b5860323f74d1a036ebfcdecc4372050417338). Set `FE=/path/to/fe` to choose the compiler for `make`.

## Build targets

Cobra is a [Fe workspace](../fe.toml) with four ingots. Run `fe tree .` from the repository root to see the dependencies.

| Ingot | Responsibility |
| --- | --- |
| [`cobra_lang`](../ingots/cobra_lang/src/lib.fe) | Shared [compiler](../ingots/cobra_lang/src/compiler/expressions.fe), [bytecode validation](../ingots/cobra_lang/src/vm/image.fe), interpreter and [language tests](../ingots/cobra_lang/src/tests.fe) |
| [`cobra`](../ingots/cobra/src/lib.fe) | Native command line, [shell](../ingots/cobra/src/shell.fe) and [diagnostics](../ingots/cobra/src/diagnostics.fe) |
| [`cobra_evm`](../ingots/cobra_evm/src/lib.fe) | [Compiler contract](../ingots/cobra_evm/src/compiler.fe), interpreter contract, [chain reads](../ingots/cobra_evm/src/reads.fe) and [contract tests](../ingots/cobra_evm/src/tests.fe) |
| [`cobra_defi`](../ingots/cobra_defi/src/lib.fe) | [Shared interpreter](../ingots/cobra_defi/src/shared.fe), [owned executor](../ingots/cobra_defi/src/raw_executor.fe), [compatibility reader](../ingots/cobra_defi/src/raw_reader.fe), [ERC-4626 adapter](../ingots/cobra_defi/src/vault.fe) and [trader](../ingots/cobra_defi/src/trader.fe) |

`make` builds the CLI and all contracts. `make evm` builds `CobraCompiler` and the core `Cobra` contract. `make reader` builds `CobraShared` and `CobraReader`. `make defi` includes both plus the executor, adapter and trader. Deploy from `.bin` with the correct constructor arguments. For `CobraShared` and `CobraExecutor`, the `.runtime.bin` template lacks the two immutable words appended during construction. [Mode tests](../tests/modes.py) measure deployed sizes including those words.

`make check` checks the workspace on both backends. Run `make test` for native and EVM tests or `make compare` to compare results and gas on Anvil.

`make runner` builds and tests the [Script Runner](playground.md). It requires Node.js 22 or newer and npm in addition to Fe. The other Make targets do not require Node.js.

## Additional validation

Run `make hardening` for the seeded Python, native and EVM comparison. It checks 500 generated scripts through source compilation and bytecode replay and 100 one-bit image mutations through both interpreters. The seed and failure case are printed for replay. `make costs` measures larger bounded programs with a 30-million-gas limit in a private Anvil instance. These are optional, local checks and are kept separate from `make test`.

## Native CLI

The native CLI runs scripts and compiles EVM bytecode offline. Both `msg.sender` and `self.address` are zero. The CLI can encode calldata. Operations that query chain state or invoke a contract raise `ContextError`. Use [`CobraShared`](raw-calls.md#read-an-arbitrary-method) for static reads, [delegation](modes.md#delegatecall) for actions by a host or [owned execution](raw-calls.md#build-and-invoke) for a dedicated account.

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

## Interactive shell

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

`./out/cobra examples/scores.cobra` runs the dictionary comprehension below.

```python
scores = {'Ada': [7, 9, 8], 'Lin': [4, 8, 7], 'Sol': [10, 10, 9]}
totals = {name: sum(scores[name]) for name in scores}
[name for name in totals if totals[name] >= 24]
# => ['Ada', 'Sol']
```

The shell keeps definitions, variables and state fields. Each submission recompiles the bounded source history to preserve name bindings and executes only the new statements. An error discards the entire submission, including any changes made before the error. Use `.reset` for a fresh session or `.quit` to leave. Running a file, `-c` or `run` starts fresh each time.

## Implementation

[The lexer](../ingots/cobra_lang/src/lexer.fe) produces indentation tokens. [The compiler](../ingots/cobra_lang/src/compiler.fe) parses expressions by precedence and emits bytecode with a separate source map. [The VM](../ingots/cobra_lang/src/vm.fe) checks the image layout and all instruction operands before execution. This includes the length and contents of every referenced string, even in skipped code. Stack depth, local initialization, frame boundaries and instruction budget are checked as execution proceeds.

When embedding Cobra in Fe, `prepare` returns a reusable image with its field keys. Use `load_field` to supply starting values. On success, `interpret` publishes the field changes for the next run. On error, the last successful values remain intact. The `original` values stay at the last host load. If the host needs a scalar result, check `Output.scalar()` before persisting any changes. The [contract](../ingots/cobra_evm/src/lib.fe) does this for `commit`.

The lexer packs short names into Fe's `String<31>` so the compiler can match keywords, units and built-ins directly. Local variables and functions still use their full source text for name lookup.

`make evm` writes per-function size reports to `out/evm/CobraCompiler.sizes.txt` and `out/evm/Cobra.sizes.txt`. With Fe `f343aa324` and `-O s`, the current local compiler runtime uses 24,314 of 24,576 bytes; the core interpreter uses 24,185, the optional read-only reader 23,674 and the executor 23,085. `make compare` checks the limit for each contract. See the [technical overview](technical-overview.tex) for the architecture and current constraints.

The [operator table](../ingots/cobra_lang/src/compiler/operators.fe) defines each infix operator's precedence and opcode in one Fe `match`. Fe evaluates that function at build time to produce seven lookup words and a bit mask for chained comparisons. Augmented assignments such as `+=` carry the corresponding binary opcode with precedence zero, which ends an expression. The parser can tell whether the next token continues a chain like `low <= price < high` with one bit test. The `infix_lookup` test checks every possible token byte against the original function.

At build time, Fe's `Reflect` capability reads the [token message declarations](../ingots/cobra_lang/src/ethereum.fe). For example, `ownerOf(uint256)` takes a token ID and returns an address. Cobra adds the target contract as the first argument, so `erc721.owner_of(token, id)` takes two inputs. The VM checks that the token address and the reply fit in 160 bits while allowing a wider ID. Fe packs these rules and the other built-in argument counts into three 256-bit constants shared by the compiler and VM. The VM also uses these rules to distinguish unsigned numeric helpers from reads that take a contract address. A flag in each entry tells the VM whether the operation supports `try_`. If you embed the VM from Fe, the read callback returns `Result<Fault, MemBuffer>`. The [EVM host](../ingots/cobra_evm/src/reads.fe) returns a byte buffer for single and multiword reads. The [market decoders](../ingots/cobra_lang/src/ethereum/markets.fe) check the fields before exposing tuples. Reflection runs only when building Cobra.

A v1 image begins with the bytes `43 42 01` in hex, then a one-byte constant count, that many 32-byte words and a sequence of three-byte instructions. Each instruction has a one-byte [opcode](../ingots/cobra_lang/src/op.fe) and a big-endian unsigned 16-bit operand. Jumps use absolute instruction indices. Numbers use big-endian words. A string starts with a one-byte length and occupies whole words. A source field key is one word containing its length byte, identifier and zero padding. Raw bytecode may use any 32-byte key in the caller’s namespace. Source evaluation carries a separate mapping from instruction indices to source offsets. The `BUILTIN` opcode takes a fixed-arity [operation number](../ingots/cobra_lang/src/ethereum.fe). Earlier v1 images still run on this interpreter. The six bitwise opcodes follow `BUILTIN`. The next three opcodes take an item count. `UNPACK` and `REVERSE` accept 2 through 64, and `TUPLE` accepts 0 through 64. The four dictionary methods and `ARGS` use zero operands. `TRY_READ` takes a token, market or adapter read operation number and shares the corresponding `BUILTIN` signature. `GLOBAL_LOAD` reads a module-level slot from a function frame; operand 64 produces a name error for a missing binding. Older interpreters reject images that use unsupported opcodes. This format can change before a stable release.

See [resource limits](errors.md#resource-limits) for the bounds enforced by both hosts.

## Verification

To check the documentation after editing it, run `make native` and `python3 -B tests/docs.py`. The [documentation check](../tests/docs.py) compiles every `python` code block as Cobra, verifies `# =>` results against both native execution paths and checks local links. Put new scripts in [the example index](examples.md).

- `make test` runs formatting, Fe checks and native and EVM tests at O0 and O2. The Fe EVM tests check persistence, caller isolation, preview and rollback in a local test VM. The command also runs [CPython comparisons](../tests/differential.py), shell rollback checks and malformed-image cases using Python 3.
- `make compare` requires Python 3 and Anvil with Osaka, `debug_traceCall` and `eth_simulateV1` support. Set `ANVIL=/path/to/anvil` to select the executable. [The harness](../tests/evm.py) compares native and EVM bytecode, replays the documented `# =>` results on the EVM, checks error locations and prints [gas usage](gas.md). It simulates deployment and calls on a private Anvil instance, including three blocks of check-ins. The [execution mode tests](../tests/modes.py) also check delegation, authorization and rollback during vault migration. No transactions leave Anvil.
- `make fork` runs the optional [Ethereum fork tests](../tests/mainnet.py) with `FORK_RPC_URL` set to an archive endpoint. These check the block hash, compare source calls with local bytecode replay, preview and commit the ETH drawdown example using RPC-compiled bytecode, and simulate one- and two-hop trades. No private key is required.

## Logo

[Scalable logo](../assets/cobra.svg), [transparent PNG](../assets/cobra-transparent.png) and [original artwork](../assets/cobra.png).

[All logo files](../assets/README.md) include icons, light and dark headers, and a social preview.
