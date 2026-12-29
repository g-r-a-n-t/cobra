[Cobra](../README.md) / [Documentation](README.md)

# Errors and limits

## Error locations

A source call reports `CobraError(uint8 code, uint256 at)`. The first four bytes of the revert data are `0xfc5ec2c0`. The next two 32-byte words are the error code and location. A provider may put these bytes in the RPC error's `data` field.

| Method | Meaning of `at` |
| --- | --- |
| `compile`, `eval`, `evalRepr` and source variants with arguments | Zero-based byte offset in source |
| `execute`, `executeRepr`, `preview`, `commit` and bytecode variants with arguments | Zero-based instruction index |

The CLI reports one-based lines and columns. In `7 // 0`, the first slash is at byte offset 2, column 3.

```text
line 1, column 3
    7 // 0
      ^
ZeroDivisionError: integer division or modulo by zero
```

For a bytecode failure involving only temporary fields, replay the source with `eval` at the same block, with the same sender and inputs. `preview` and `commit` load saved fields, so `eval` can take a different branch. Errors that apply to the entire call may report position zero.

## Source and types

| Code | Meaning | Diagnostic |
| ---: | --- | --- |
| 1 | Syntax | Delimiters, commas, colons and unsupported syntax |
| 2 | Indentation | Indent a block with consistent spaces |
| 3 | Unknown or uninitialized name | Spelling, assignment on every path and order of function definitions |
| 12 | True division | Choose `//`, `ceildiv` or `muldiv` |
| 13 | Wrong argument count | Check the positional parameters, including the target of a protocol read |
| 14 | Missing return | Make every executed function path return a value |
| 15 | Type error | Check operands. Use `evalRepr` or `executeRepr` for a collection or string |
| 16 | Index out of range | Check `len` before indexing, including `msg.args` |
| 17 | Missing dictionary key | Test membership or use `get(key, default)` |
| 24 | Too few values | Check the length of the value being unpacked |
| 25 | Too many values | Match the pattern to the full tuple or slice it first |

## Execution

| Code | Meaning | Diagnostic |
| ---: | --- | --- |
| 4 | Resource limit | Reduce source, nesting, arguments, fields or intermediate allocations |
| 5 | Overflow | Check signed bounds and intermediate products. Consider `muldiv` |
| 6 | Division by zero | Check the divisor, including the expected value in `price_impact` |
| 7 | Negative exponent | Use nonnegative powers and explicit division |
| 8 | Zero step | Check the stride in a range or slice |
| 9 | Invalid bytecode | Recompile from trusted source and verify the interpreter version |
| 10 | Instruction budget exhausted | Bound the loop or split the calculation |
| 11 | Assertion failed | Check the script's assumptions, such as a deadline or minimum |
| 18 | Inexact amount | Use an exact unit literal or a decimal string representable at the chosen scale |
| 19 | Invalid input | Check nonnegative amounts, decimal places, tolerances and reserve bounds |
| 20 | Bad address | Supply a 160-bit unsigned integer. Builders also reject a zero destination. |
| 21 | Missing EVM context | Use the [fork runner](quickstart.md#value-sdai-shares-in-weth) for chain reads |
| 22 | Contract read failed | Check the chain, target code, selector, reply layout and forwarded gas |
| 23 | Negative shift | Supply a nonnegative bit count |
| 26 | Raw call unavailable | Use `raw_staticcall` for reads. Only [delegated execution](modes.md#delegatecall) and [owned execution](raw-calls.md#build-and-invoke) allow `raw_call`. |
| 27 | Invalid hex input | Supply even-length hexadecimal digits to `bytes.from_hex` |
| 28 | Saved field unavailable | Remove all `state.*` accesses from shared scripts or deploy an [owned executor](modes.md#owned-interpreter). |

`try_` forms of contract reads can recover from missing code, reverts, malformed replies and results outside the signed range. They still enforce input types and addresses. Always check the status before [unpacking the result](defi.md#handling-failures). An unsuccessful script cannot partially commit state.

## Resource limits

| Resource | Limit |
| --- | ---: |
| Source per script | 4,096 bytes |
| Compiled instructions | 2,048 |
| Complete v1 bytecode image | 14,308 bytes |
| Constant pool | 255 words of 32 bytes |
| Instructions executed per invocation | 10,000 |
| Input arguments | 64 integers |
| Local slots including compiler temporaries | 64 per frame |
| Live operand values | 64 |
| Open list and dictionary builders | 64 |
| Nested function calls | 16 |
| Different field keys referenced per image | 16 |
| Source field name | 31 ASCII bytes |
| Decoded string literal | 255 bytes |
| Heap allocations | 512 objects and 4,096 elements |
| Nested collection depth and expanded size | 8 levels and 2,048 nodes |
| Unpacking depth | 8 levels |

The operand limit applies across function calls. A 64-element tuple literal fits on an empty stack. Using that literal inside `1 + len(…)` requires a 65th slot because the `1` is still on the stack. Exceeding the stack limit raises error 4. An instruction that tries to consume a missing operand raises error 9.

For a file or piped script, the CLI reads at most one byte past the source or image limit. It rejects the entire input if it is too long. The interactive shell discards the rest of an oversized line before accepting another command. Calls with more than 64 arguments to a `WithArgs` method return error 4 at position zero before Cobra compiles or runs the script.

A dictionary entry uses two heap elements and each string byte uses one. Repeated references count each time in the expanded size. Rebuilding an immutable list on every iteration can exhaust the heap even if the final list is short. Prefer a comprehension or a generator with `sum`, `any` or `all`. The parser also bounds expression and statement nesting.

The shell retains source and heap history across successful submissions. Use `.reset` for a fresh session. The VM's instruction budget and EVM gas are independent. A call can run out of gas or exceed an RPC limit before reaching a Cobra limit. See the [implementation constants](../ingots/cobra_lang/src/lib.fe) and [gas measurements](gas.md).
