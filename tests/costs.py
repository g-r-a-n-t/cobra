"""Reproducible local EVM cost probes for bounded Cobra scripts."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from evm_host import ACCOUNT, COMPILER, local_evm, script_requests, word

ROOT = Path(__file__).resolve().parents[1]


def programs():
    for n in (50, 100, 150, 200, 225, 250, 275, 300):
        yield f'dict {n}', f'd = {{i: i for i in range({n})}}\nlen(d)'
        yield f'dict equality {n}', f'a = {{i: i for i in range({n})}}\nb = {{i: i for i in range({n})}}\na == b'
    for n in (250, 500, 750, 1000):
        yield f'generator {n}', f'sum(i * i for i in range({n}))'
        yield f'list {n}', f'len([i for i in range({n})])'
    for n in (50, 75, 100):
        yield f'repeated equality {n}', f'a = {{i: i for i in range({n})}}\nb = {{i: i for i in range({n})}}\nfor j in range(5):\n    assert a == b\n1'
    yield 'fuel 10000', 'while True:\n    1'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--gas', type=int, default=30_000_000)
    args = parser.parse_args()
    root = args.root.resolve()
    compiler = (root / 'out/evm/CobraCompiler.runtime.bin').read_text().strip()
    runtime = (root / 'out/evm/Cobra.runtime.bin').read_text().strip()
    override = {ACCOUNT: {'code': '0x' + runtime, 'stateDiff': {
        '0x' + word(0).hex(): '0x' + word(int(COMPILER, 16)).hex()}},
        COMPILER: {'code': '0x' + compiler}}
    with local_evm() as rpc, tempfile.TemporaryDirectory() as temp:
        request = script_requests(rpc)
        dest = Path(temp) / 'work.cob'
        for name, source in programs():
            if dest.exists():
                dest.unlink()
            built = subprocess.run([root / 'out/cobra', 'compile', '-', dest], input=source.encode(),
                                   capture_output=True, timeout=10)
            if built.returncode:
                print(name, 'compile error', built.stderr.decode().splitlines()[-1], flush=True)
                continue
            image = dest.read_bytes()
            tx = {**request('executeRepr', image), 'gas': hex(args.gas)}
            trace = rpc('debug_traceCall', tx, 'latest',
                        {'tracer': 'callTracer', 'stateOverrides': override})
            used = int(trace['gasUsed'], 16)
            error = trace.get('error')
            output = trace.get('output', '')
            status = (f'CobraError {int(output[10:74],16)}' if output.startswith('0xfc5ec2c0') else error or 'ok')
            print(f'{name:20} source {len(source):4} image {len(image):5} gas {used:>10,} {status}', flush=True)


if __name__ == '__main__':
    main()
