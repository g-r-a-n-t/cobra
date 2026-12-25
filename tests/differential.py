"""Compare the native source and bytecode paths with CPython on fixed test data."""
from pathlib import Path
from random import Random
import subprocess
import tempfile

from images import image_cases, maximum_image

ROOT = Path(__file__).resolve().parents[1]
COBRA = ROOT / "out" / "cobra"


def invoke(*args, stdin="", ok=True):
    p = subprocess.run([COBRA, *args], cwd=ROOT, input=stdin, capture_output=True,
                       text=True, timeout=5)
    assert p.returncode == (0 if ok else 1), (args, p.returncode, p.stdout, p.stderr)
    return p


def expressions():
    # Only expressions produced here are evaluated by Python.
    yield from ("-2**2", "2**3**2", "True + True", "-7 % 3", "7 // -3",
                "0xA_B + 0b11 + 0o23", "max(-7, -9, -1)", "abs(-2**120)",
                "1 < 2 < 3 < 4", "False and 1 // 0", "0 or 1 and 8",
                "sum(sum(x+y for x in range(y)) for y in range(8))",
                "all(1 // (1-x) < 0 for x in range(3))",
                "any(1 // (2-x) for x in range(1, 4))")
    yield from (
        "1 not in [2,3]", "1 not in [2] in [[2]]", "1 not in [1] in 1//0",
        "'x' not in {'y': 3}", "[i for i in range(5) if i not in [1, 3]]",
        "[]", "{}", "''", "'# not a comment'", "['a', -2, False, [3], {}]",
        "'hello, ' + 'Cobra'", "['one'] + ['two']", "'bra' in 'Cobra'", "'' in ''",
        "['ok' in 'okay', 0 in [False]]", "[1, True] == [True, 1]",
        "{'a': 1, 'b': 2} == {'b': 2, 'a': 1}", "{1: 4, True: 5, 2: 6}",
        "{'key': [[3,4], [5,6]]}['key'][-2][1]", "1 in {1: False}",
        "len({'a': 1, 'a': 3})", "not [] and not {} and not ''", "[] or 'yes'",
        "sum([1,2,3])", "all([1, 'x', []])", "any(['', 0, {}])",
        "[i*i for i in range(8) if i%2][::-1]", "{x: x*x for x in range(5)}",
        "[i+2 for i in [3, 1, -4]]", "{c: [c, c+c] for c in 'Cobra'}",
        "[k for k in {'z':1, 'a': 2, 'z': 3}]", "sum(x for x in {1:2, 3:4})",
        "[[x*y for y in range(3)] for x in range(4)]",
        "[[x+1 for x in x] for x in [[1],[2,3]]]",
        "[i for i in range(4) if i in [0,3]]", "all(s for s in 'test')",
        "any(1 // x for x in [1, 0])", "sum(len(s) for s in ['Fe', 'Cobra'])",
        "sum([x*x for x in range(6)])", "{i % 2: i for i in range(6)}",
        "'x'[:0]", "['a', 'b',][-1]", "'Cobra'[0]",
        "['a' == ['a'], [] == 0, {} != [], 'a' != 1]",
        repr("tabs\tand\nlines\r\\'\""), repr("it's fine"), repr("x"*70),
    )
    # The conditional binds below "or". Both branches can themselves be
    # nested inside a slice, argument, reduction, or comprehension.
    yield from (
        "1 or 2 if False else 3", "0 if 1 and 2 else 1 // 0",
        "1 if 0 or 2 else 3", "1 if False else 0 or 3",
        "1 if True else 2 if False else 3", "(1 if True else 2) if False else 3",
        "1 if (0 if [] else 1) else 3", "'x' if 1 < 2 < 3 else 'y'",
        "(1 if True else 1 // 0) + (1 // 0 if False else 2)",
        "max(4 if True else 7, 5 if False else 6)",
        "'Cobra'[1 if True else 0:4 if True else 3:2 if True else 1]",
        "([2] if True else [3])[0]", "{'if': 'else'}['if'] if 1 else 'x'",
        "sum([1, 2] if [] else [3, 4])", "sum(range(4 if True else 0))",
        "sum(10 // x if x else 0 for x in [0, 1, 2, 3] if x != 2)",
        "[x if x % 2 else -x for x in range(6) if x > 0]",
        "[x for x in ([1, 2] if True else []) if (x if x > 1 else 0)]",
        "{x if x else 7: x + 1 if x < 2 else -x for x in range(3) if x < 3}",
        "[x for x in [0, 1] if x] if [] else [1 if n else 2 for n in [0, 1]]",
    )
    yield "1 if 0 else " * 16 + "42"
    # Locals keep their full names across the 31-byte inline string boundary.
    # Distinguish pairs sharing a prefix, a suffix, or both.
    for width in (30, 31, 32, 33, 64):
        stem = "x" * (width - 4)
        outer = "a" + stem + "sum"
        for inner in ("b" + stem + "sum", "a" + stem + "sun", "a" + stem + "sumx"):
            yield f"[[{outer} + {inner} for {inner} in [2]] for {outer} in [1]]"
    for items in ("[]", "[5, 4, 3]", "'ETH'", "{'a': 1, 'b': 2}", "range(7, -4, -3)"):
        for start in ("", ", 1", ", -2", ", True"):
            yield f"[[i, x] for i, x in enumerate({items}{start})]"
            yield f"{{i: x for i, x in enumerate({items}{start}) if i % 2}}"
    yield from (
        "sum(i * x for i, x in enumerate(range(9, -2, -3), -1) if i)",
        "all(i or x for i, x in enumerate([1, 0]))",
        "[[i, [i + x for i, x in enumerate(xs)], i] for i, xs in enumerate([[1,2], [3]])]",
        "[i for i, x in enumerate([7] if True else [], 3 if False else 4)]",
        "[x for x, x in enumerate([10, 20])]",
        "[i for i, x in enumerate([3], ~(-1 << 255))]",
    )
    yield from (
        "()", "(1)", "1,", "(False,)", "1,2,3", "('ETH', 2, [1, 2], {})",
        "((1,2), (3,4))[1][0]", "(1,) + (2,3)", "(1,2,3)[::-1]",
        "(1, 2, 3)[1:2]", "() or (2,)", "not (0,)", "len((1,2))",
        "(1, 2) != [1, 2]", "(True,) == (1,)", "(1, 2) in [(1, 2)]",
        "{('x',1): 42}['x',1]", "{(1,): 'x'}[1,]", "{(): 1, (1,): 2}",
        "{(0,1): 2, (False,True): 3}", "((1, 2), 3) in {((1,2), 3): 4}",
        "(1 if True else 2, 3 if False else 4)", "sum((1, 2, 3))",
        "[a*b for a,b in [(1,2), (3,4)] if a > 1]",
        "{(x,y): x+y for x,y in [(1,2),(1,3)]}",
        "[x for x in enumerate('ETH', 1)]", "[(i,x) for (i,x) in enumerate('ETH')]",
        "[[i,a,b] for i,(a,b) in enumerate([(1,2),(3,4)], -1)]",
        "[a+b for [a,b] in ['AB','CD']]", "[k for k in {('X',1): 5}]",
        "[a+b for a,b in {(1,2): 3,(3,4): 7}]",
        "sum(a+b+c for a,(b,c) in [(1,(2,3)),(4,[5,6])])",
        "[(i, x) for i,x in []]", "[x for x,x in [(1,2),(3,4)]]",
    )
    yield from (
        "(\n 1 +\n 2 * 3\n)",
        "(\n 0 if False\n else 7\n)",
        "[\n n ** 2  # comment with ]\n for n in range(9,)\n if n % 2\n]",
        "{\n n: n * n\n for n in [1,2,3]\n}",
        "min(\r\n 1,\r\n 3,\r\n)",
        "{1: 2}.get(0, 17)", "{1: False}.get(True, 5)",
        "{(1,2):'a'}.get((1,2), 'b')",
        "{'a':{'b':3}}.get('a', {}).get('b', 42)",
        "[k for k in {3: 9, 1: 7, 3: 8}.keys()]",
        "[v for v in {0: 1, 1: 2, False: 3}.values()]",
        "[(k,v) for k,v in {'a': 1,'b': 2, 'a': 3}.items()]",
        "sum(n*v for (n,v) in {4:7,3:2}.items())",
        "[[x,y] for (x,y),a in {(1,2): 3,(4,5): 6}.items() if a > 4]",
        "(\n 'x'\n not in\n {'e': 2}\n)",
    )
    # Exercise both orders of every pair of numeric infix operators.
    # Keep the exponent chain small and division operands nonzero.
    operators = ("or", "and", "==", "!=", "<", "<=", ">", ">=",
                 "|", "^", "&", "<<", ">>", "+", "-", "*", "//", "%", "**")
    for left in operators:
        for right in operators:
            # Shifts bind more loosely than subtraction. Avoid a negative count.
            middle = 4 if left in ("<<", ">>") and right == "-" else 2
            yield f"7 {left} {middle} {right} 3"
    yield from ("1 < 2 in [2]", "1 in [1] == [1]", "1 not in [1] == 1 // 0",
                "2 in [2] not in [[1]]", "not 3 in [1] and 7", "-2 ** 2 ** 3")
    yield from ("~2**3", "1 << ~-4", "-1 << 255", "(-1 << 255) >> 255",
                "0 << 256", "2**254 >> 256", "-17 >> 2**200", "~(-1 << 255)",
                "0xabcdef >> 8 & 255", "7 & 1 == 1 < 1 << 2", "True << True")
    for op in ("&", "^", "|"):
        for a in (True, False, -1, 2**254):
            for b in (True, False, 0, -3):
                yield f"{a} {op} {b}"
    for value in ("'Cobra'", "[1,2,3,4,5]", "[]"):
        for bounds in (":", "::-1", ":-1:-1", "-1::-2", "2:-20:-1", "-40:40:2",
                       "3:1", "4:1:-2", "::2**200", "::-2**200", "1:3:"):
            yield f"{value}[{bounds}]"
    rng = Random(704)
    for _ in range(32):
        x = rng.randint(-10**20, 10**20)
        y = rng.choice([-17, -3, -1, 1, 2, 11])
        yield f"{x} // {y}"
        yield f"{x} % {y}"
        yield f"{x} + ({x} - {y}) * {y}"
        yield f"{y} < {x} <= {x} and {x} != 0"
        a, b = rng.randint(-20, 20), rng.randint(-20, 20)
        yield f"sum(i**2 for i in range({a}, {b}, {y}) if i % 3)"


def loop_cases():
    # Exercise the same search over different containers and step directions.
    for values in ([], [0, 2, 4], [1, 4, 3, 7], {7: 9, 3: 4}, range(9), range(7, -4, -2)):
        for target in (1, 3, 7, 11):
            result = next((n for n in values if n % 2 and n >= target), -1)
            yield (f"for n in {values!r}:\n"
                   "    if n % 2 == 0:\n"
                   "        continue\n"
                   f"    if n >= {target}:\n"
                   "        break\n"
                   "else:\n"
                   "    n = -1\n"
                   "n"), result
    for items in ([], [0, 4], range(-1, 5), range(4, -5, -1)):
        for start in (-3, 0, 5):
            mask = sum(1 << (i - start) for i, n in enumerate(items, start) if n > 0)
            yield (f"mask = 0\nfor i,n in enumerate({items!r},{start}):\n"
                   "    if n <= 0:\n        continue\n"
                   f"    mask |= 1 << (i - ({start}))\nmask"), mask
    # Link multiple pending jumps of each kind past instruction 255.
    padding = "    count += 1\n" * 65
    yield ("count = 0\nfor i in range(4):\n" + padding +
           "    if i == 0:\n        continue\n"
           "    if i == 1:\n        break\n"
           "    if i == 2:\n        continue\n"
           "    break\nelse:\n    assert False\ncount"), 130
    for stop in (0, 1, 4, 7, 8, 12):
        result = next((n for n in range(1, stop + 1) if n % 2 and n >= 7), -1)
        yield (f"n = 0\nwhile n < {stop}:\n"
               "    n += 1\n"
               "    if n % 2 == 0:\n"
               "        continue\n"
               "    if n >= 7:\n"
               "        break\n"
               "else:\n"
               "    n = -1\n"
               "n"), result


def unpack_cases():
    # Compare direct stack transfers, immutable tuples and list unpacking.
    for width in (2, 3, 4, 9, 31, 32, 63, 64):
        keys = [f"x{i}" for i in range(width)]
        names = ",".join(keys)
        values = tuple(range(width))
        for rhs in (",".join(map(str, values)), repr(values), repr(list(values))):
            yield f"{names} = {rhs}\n{names}", values
        yield (f"{names} = {values!r}\n{names} = {','.join(reversed(keys))}\n{names}",
               values[::-1])
    yield "x,y=2,3\nx,y=y,x\nx,y", (3, 2)
    yield "def split(n):\n  return n//7, n%7\nq,r=split(25)\nq,r", (3, 4)
    yield "a,b='Fe'\na,b", ("F", "e")
    yield "(x,y) = {2:5,3:6}\nx,y", (2, 3)
    yield "s=0\nfor a,(b,c) in [(1,(2,3)),(4,(5,6))]:\n  s+=a*b*c\ns", 126
    yield "state.a, (b,state.c) = 3, (4,5)\nstate.a,b,state.c", (3, 4, 5)
    yield "state.a,state.b=1,2\nstate.a,state.b=state.b,state.a\nstate.a,state.b", (2, 1)
    yield "x, x, x = 4, 5, 6\nx", 6
    yield "(x, y), z = [1, 2], 3\nz, x, y", (3, 1, 2)
    yield "[x, (y, z)] = 1, (2, 3)\nx, y, z", (1, 2, 3)
    yield "def enumerate(n):\n  return [(n, n+2)]\n[a+b for a,b in enumerate(4)]", [10]
    yield "for [i, x] in enumerate(range(515)):\n  n=x\nn", 514


def assignment_cases():
    for target in ("n", "state.n"):
        for value in (-17, -1, 0, 1, 17):
            for divisor in (-5, 3):
                q, r = divmod(value, divisor)
                for op, answer in (("//=", q), ("%=", r)):
                    yield f"{target} = {value}\n{target} {op} {divisor}\n{target}", answer
            for op, answer in (("&=", value & 5), ("|=", value | 5), ("^=", value ^ 5),
                               ("<<=", value << 5), (">>=", value >> 5)):
                yield f"{target} = {value}\n{target} {op} 5\n{target}", answer
            for exponent in (0, 3, 4):
                yield f"{target} = {value}\n{target} **= {exponent}\n{target}", value ** exponent


def amounts():
    """Independent integer reference for amounts that exceed one product word."""
    rng = Random(2026)
    for _ in range(12):
        a, b = rng.randrange(2**200, 2**254), rng.randrange(2**200, 2**254)
        d = rng.randrange(2**254, 2**255)
        args = f"{a}, {b}, {d}"
        q, r = divmod(a * b, d)
        yield f"muldiv({args})", q
        yield f"muldiv_up({args})", q + (r != 0)
        yield f"bps({a}, 9999)", a * 9999 // 10000
        yield f"ceildiv({d}, {b})", (d + b - 1) // b
    for places in (0, 2, 6, 8, 18, 36, 76):
        for amount in (0, 1, 25_500_000, 2**255 - 1):
            digits = str(amount).zfill(places + 1)
            text = digits[:-places] + "." + digits[-places:] if places else digits
            yield f"units('{text}', {places})", amount
            yield f"format_units({amount}, {places})", text


def check_input_limits(directory):
    source = b"42 #" + b"x" * 4092
    for mode, valid, answer, error in [
        ([], source, b"42\n", b"LimitError"),
        (["run"], maximum_image(), b"31\n", b"BytecodeError"),
    ]:
        path = directory / "bounded"
        path.write_bytes(valid)
        assert invoke(*mode, path).stdout.encode() == answer
        p = subprocess.run([COBRA, *mode, "-"], input=valid, capture_output=True, timeout=5)
        assert p.returncode == 0 and p.stdout == answer, p
        path.write_bytes(valid + b"x" * 65536)
        assert error.decode() in invoke(*mode, path, ok=False).stderr
        # A shared file offset tells us how much stdin the child consumed.
        with path.open("rb") as stream:
            p = subprocess.run([COBRA, *mode, "-"], stdin=stream, capture_output=True, timeout=5)
            assert p.returncode == 1 and error in p.stderr, p
            assert stream.tell() == len(valid) + 1

    dest = directory / "oversized.cob"
    assert "LimitError" in invoke("compile", "-", dest, stdin=source.decode() + "x", ok=False).stderr
    assert not dest.exists()
    # Drop the whole long line, then recover at the next command. A failed
    # multiline suite must not run its prefix or leave the session stuck.
    p = invoke(stdin="n=7\n" + " " * 8192 + "n=9\nn\n"
                     "if True:\n  n=11\n" + "  # data\n" * 600 + "\nn\n.quit\n")
    assert p.stderr.count("LimitError") == 2 and p.stdout.count(">>> 7\n") == 2, p.stdout
    print("File, stdin and shell input limits agree")


def main():
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        check_input_limits(directory)
        for index, expression in enumerate(expressions(), start=1):
            expected = repr(eval(expression)) + "\n"
            direct = invoke("-c", expression).stdout
            assert direct == expected, (expression, direct, expected)
            image = directory / f"{index}.cob"
            invoke("compile", "-", image, stdin=expression)
            assert image.read_bytes()[:3] == b"CB\x01"
            replay = invoke("run", image).stdout
            assert replay == expected, (expression, replay, expected)
        print(f"{index} expressions agree with CPython through both execution paths")

        for name, cases in (("amount", amounts), ("loop", loop_cases),
                            ("assignment", assignment_cases), ("unpacking", unpack_cases)):
            for index, (text, expected) in enumerate(cases(), start=1):
                assert invoke("-c", text).stdout == repr(expected) + "\n", text
                image = directory / f"{name}-{index}.cob"
                invoke("compile", "-", image, stdin=text)
                assert invoke("run", image).stdout == repr(expected) + "\n", text
            print(f"{index} {name} cases agree with Python through both execution paths")

        # One image, many independent sets of arguments. Decimal and hex
        # spellings both end up as signed 256-bit values.
        program = "def args():\n    return msg.args\nargs()"
        image = directory / "args.cob"
        invoke("compile", "-", image, stdin=program)
        for args in [(), ("0",), ("0xAB", "-1", "+4"), (str(-2**255), str(2**255-1)),
                     tuple(map(str, range(64)))]:
            expected = repr(tuple(int(n, 0) for n in args)) + "\n"
            assert invoke("-c", program, "--", *args).stdout == expected
            assert invoke("run", image, "--", *args).stdout == expected
        for bad in ("", "0x", "0x0x1", "0X0x4", "42\n0", "1+2", "foo", "1.5",
                    str(2**255), hex(2**255), str(-2**255-1)):
            p = subprocess.run([COBRA, "run", image, "--", bad], capture_output=True, timeout=5)
            assert p.returncode == 2 and b"Argument 1" in p.stderr, (bad,p)
        p = subprocess.run([COBRA, "run", image, "--"] + ["1"]*65, capture_output=True, timeout=5)
        assert p.returncode == 2 and b"at most 64" in p.stderr, p
        assert invoke("-c", "msg.args").stdout == "()\n"
        assert invoke("-c", "sum(msg.args[0] for i in range(520))", "--", "2").stdout == "1040\n"
        assert "ContextError" in invoke("examples/token_watch.cobra", "--", "1", "2", ok=False).stderr
        print("CLI argument boundaries, isolation and replay passed")

        # EVM reads can be compiled offline, but executing them must never
        # silently substitute zero for an unavailable balance or token.
        for name in ("portfolio", "check_allowance", "check_in", "swap_check", "first_funded", "token_mask"):
            script = f"examples/{name}.cobra"
            image = directory / f"{name}.cob"
            invoke("compile", script, image)
            assert "ContextError" in invoke(script, ok=False).stderr
            assert "ContextError" in invoke("run", image, ok=False).stderr

        # Each opcode byte, including unused encodings, must terminate normally
        # or produce a controlled diagnostic, never abort the native process.
        path = directory / "opcode.cob"
        for op in range(256):
            path.write_bytes(b"CB\x01\x00" + bytes([op, 0, 0]))
            p = subprocess.run([COBRA, "run", path], capture_output=True, timeout=5)
            assert p.returncode == 1 and b"instruction" in p.stderr, (op, p)
        print("256 single-instruction malformed or unfinished images rejected")

        errors = {4: "LimitError", 9: "BytecodeError"}
        for image, expected in image_cases():
            path.write_bytes(image)
            if isinstance(expected, int):
                assert invoke("run", path).stdout == str(expected) + "\n"
            else:
                code, at = expected
                error = invoke("run", path, ok=False).stderr
                assert error.startswith(f"instruction {at}: {errors[code]}:"), error
        print("Native bytecode limits and instruction offsets agree")

        # A second compile must never truncate an existing file.
        path.write_bytes(b"keep")
        invoke("compile", "-", path, stdin="42", ok=False)
        assert path.read_bytes() == b"keep"

    p = invoke(stdin="d = {\n    'a': 2, # }\n\n    'b': 3,\n}\n"
                     "if (\n  d.get('a', 0)\n):\n    sum(\n       d.values(),\n    )\n\n"
                     "d.items()\n.quit\n")
    assert not p.stderr and "... 5\n" in p.stdout and ">>> [('a', 2), ('b', 3)]" in p.stdout, p
    p = invoke("-c", "x = (\n  1\n  // 0\n)", ok=False)
    assert "line 3, column 3" in p.stderr, p
    p = invoke(stdin="xs = [\n.reset\nmsg.args\n.quit\n")
    assert ">>> ()\n" in p.stdout and not p.stderr, p
    for row, msg in (("[1]", "not enough values"), ("[1,2,3]", "too many values")):
        p = invoke("-c", f"a, b = {row}", ok=False)
        assert "line 1, column 6" in p.stderr and msg in p.stderr, p
    # A failed nested assignment rolls back local, heap and state changes.
    p = invoke(stdin="a, state.b = 1, 2\na, state.b, (x,y) = 8, 9, [3]\na, state.b\n.quit\n")
    assert "not enough values" in p.stderr and ">>> (1, 2)\n" in p.stdout, p
    assert "LimitError" in invoke("-c", ",".join(["0"]*65), ok=False).stderr
    assert "LimitError" in invoke("-c", ",".join(["x"]*65)+"=[]", ok=False).stderr
    assert invoke("examples/net_quotes.cobra").stdout == "('B', '0.499250250000000000', '0.000249750000000000')\n"
    p = invoke("-c", "mask = 4\nmask >>= -1", ok=False)
    assert "line 2, column 6" in p.stderr and "negative shift count" in p.stderr
    p = invoke("-c", "x = 4\n3 // (x - 4)", ok=False)
    assert "line 2, column 3" in p.stderr and "ZeroDivisionError" in p.stderr
    p = invoke("-c", "bytes.from_hex('zz')", ok=False)
    assert "line 1, column 1" in p.stderr and "even-length hexadecimal input" in p.stderr
    assert "LimitError" in invoke("-c", "while True:\n    1", ok=False).stderr
    assert "LimitError" in invoke("-c", "1 if 0 else " * 17 + "42", ok=False).stderr
    p = invoke(stdin="items = [0, 1]\nxs = [i for i in items if i]\n"
                     "xs[0] if xs else 1 // 0\n.quit\n")
    assert ">>> 1\n" in p.stdout and not p.stderr, p
    p = invoke(stdin="x = 0\nfor i in range(3):\n    x += 1\n    break\nelse:\n    x = 99\n\nx\ncontinue\nx\n.quit\n")
    assert p.stdout.count(">>> 1\n") == 2 and "SyntaxError" in p.stderr, p
    p = invoke(stdin="state.n = 25\nstate.n //= 0\nstate.n %= 6\nstate.n **= 3\nstate.n\n.quit\n")
    assert "ZeroDivisionError" in p.stderr and ">>> 1\n" in p.stdout, p
    assert invoke("examples/factorial.cobra").stdout == "3628800\n"
    assert invoke("examples/squares.cobra").stdout == "165\n"
    assert invoke("examples/rebalance.cobra").stdout == "1\n"
    assert invoke("examples/compare_routes.cobra").stdout == "['two hops', 'direct', 'direct']\n"
    assert invoke("examples/split.cobra").stdout == "['33.333334', '33.333333', '33.333333']\n"
    assert invoke("examples/allowance.cobra").stdout == "False\n"
    p = invoke(stdin="a = 4\na += 2\ndef square(n):\n    return n*n\n\n"
                     "if True:\n    a = 0\n    assert False\n\n"
                     "square(a)\n.reset\na\n.quit\n")
    assert "36\n" in p.stdout and "AssertionError" in p.stderr and "NameError" in p.stderr
    p = invoke(stdin="def read():\n    return later\n\nlater = 42\nread()\n.quit\n")
    assert "42\n" in p.stdout and not p.stderr, p
    p = invoke(stdin="if '#' in 'C#':  # suite\n    ['ok']\n\n.quit\n")
    assert "['ok']\n" in p.stdout and not p.stderr, p
    assert invoke("examples/scores.cobra").stdout == "['Ada', 'Sol']\n"
    assert invoke("examples/counter.cobra").stdout == "3\n"
    p = invoke(stdin="names = ['Ada']\nstate.count = 4\n"
                     "if True:\n    state.count += 10\n    names += ['Sue']\n    assert False\n\n"
                     "state.count += 1\n[names, state.count]\n.reset\nstate.count\n.quit\n")
    assert "[['Ada'], 5]\n" in p.stdout and ">>> 0\n" in p.stdout and "AssertionError" in p.stderr
    for text, error in [("'x'[2]", "IndexError"), ("{}['x']", "KeyError"),
                        ("'x'[::0]", "ValueError"), ("state.x = []", "TypeError"),
                        (repr("a" * 256), "LimitError"), ("[x for x in range(2048)]", "LimitError")]:
        assert error in invoke("-c", text, ok=False).stderr, text
    print("CLI examples, diagnostics, session isolation and error rollback passed")


if __name__ == "__main__":
    main()
