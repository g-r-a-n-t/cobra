"""Seeded native, EVM source, and EVM bytecode comparisons for Cobra."""
import argparse
import ast
from pathlib import Path
import random
import subprocess
import tempfile

from evm_host import ACCOUNT, COMPILER, local_evm, script_requests, word


SEED = 0xC0B4A


def integer(rng, depth=0):
    if depth >= 3 or rng.randrange(4) == 0:
        return str(rng.randrange(-50, 51))
    lhs = integer(rng, depth + 1)
    kind = rng.randrange(9)
    if kind < 4:
        rhs = integer(rng, depth + 1)
        return f"({lhs} {['+', '-', '*', '^'][kind]} {rhs})"
    if kind < 6:
        rhs = rng.choice([-9, -3, -2, -1, 1, 2, 3, 9])
        return f"({lhs} {['//', '%'][kind - 4]} {rhs})"
    if kind < 8:
        return f"({lhs} {['<<', '>>'][kind - 6]} {rng.randrange(5)})"
    return f"({lhs} if {rng.randrange(-5, 6)} < {rng.randrange(-5, 6)} else {integer(rng, depth + 1)})"


def cases(count=200, seed=SEED):
    rng = random.Random(seed)
    for _ in range(count):
        mode = rng.randrange(6)
        if mode == 0:
            text = integer(rng)
        elif mode == 1:
            items = [integer(rng, 2) for _ in range(rng.randrange(1, 6))]
            text = f"sum([{', '.join(items)}])"
        elif mode == 2:
            n, stride, bias = rng.randrange(1, 35), rng.randrange(1, 6), rng.randrange(-7, 8)
            text = f"sum(i * i + ({bias}) for i in range({n}) if i % {stride})"
        elif mode == 3:
            nums = [rng.randrange(-99, 100) for _ in range(rng.randrange(1, 7))]
            index = rng.randrange(-len(nums), len(nums))
            text = f"[{', '.join(map(str, nums))}][{index}]"
        elif mode == 4:
            size = rng.randrange(1, 20)
            step = rng.choice([-3, -2, -1, 1, 2, 3])
            text = f"len([i for i in range({size})][::{step}])"
        else:
            n, factor = rng.randrange(0, 50), rng.randrange(-8, 9)
            text = f"total = 0\nfor i in range({n}):\n    total += i * ({factor})\ntotal"
        if '\n' in text:
            scope = {}
            exec(compile(text[:-5], '<seeded>', 'exec'), {'__builtins__': {'range': range}}, scope)
            expected = scope['total']
        else:
            expected = eval(compile(ast.parse(text, mode='eval'), '<seeded>', 'eval'),
                            {'__builtins__': {'sum': sum, 'range': range, 'len': len}})
        assert -(1 << 255) <= expected < (1 << 255)
        yield text, expected


def output(response):
    blob = bytes.fromhex(response[2:])
    assert len(blob) >= 64 and blob[:32] == word(32)
    size = int.from_bytes(blob[32:64], 'big')
    assert len(blob) == 64 + (size + 31) // 32 * 32
    return blob[64:64 + size]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--count', type=int, default=200)
    parser.add_argument('--seed', type=lambda x: int(x, 0), default=SEED)
    args = parser.parse_args()
    root = args.root.resolve()
    runtime = (root / 'out/evm/Cobra.runtime.bin').read_text().strip()
    compiler = (root / 'out/evm/CobraCompiler.runtime.bin').read_text().strip()
    override = {
        ACCOUNT: {'code': '0x' + runtime, 'stateDiff': {
            '0x' + word(0).hex(): '0x' + word(int(COMPILER, 16)).hex()}},
        COMPILER: {'code': '0x' + compiler},
    }
    with local_evm() as rpc, tempfile.TemporaryDirectory() as temp:
        request = script_requests(rpc)
        dest = Path(temp) / 'program.cob'
        for i, (text, expected) in enumerate(cases(args.count, args.seed)):
            native = subprocess.run([root / 'out/cobra', '-c', text], capture_output=True, timeout=10)
            assert native.returncode == 0 and native.stdout == f'{expected}\n'.encode(), (i, text, native)
            source = text.encode()
            image = output(rpc('eth_call', request('compile', source), 'latest', override))
            built = subprocess.run([root / 'out/cobra', 'compile', '-', dest], input=source,
                                   capture_output=True, timeout=10)
            assert built.returncode == 0 and dest.read_bytes() == image, (i, text, built)
            dest.unlink()
            expected_word = word(1) + expected.to_bytes(32, 'big', signed=True)
            for method, data in [('eval', source), ('execute', image)]:
                actual = bytes.fromhex(rpc('eth_call', request(method, data), 'latest', override)[2:])
                assert actual == expected_word, (i, text, method, actual.hex(), expected)
        print(f'{args.count} seeded scripts agree across Python, native, EVM source, and EVM bytecode, seed {args.seed:#x}')


if __name__ == '__main__':
    main()
