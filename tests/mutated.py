"""Seeded malformed bytecode comparisons across native and EVM hosts."""
import argparse
from pathlib import Path
import random
import re
import subprocess
import tempfile

from evm_host import ACCOUNT, COMPILER, local_evm, script_requests, word
from randomized import SEED, cases, output


FAULTS = {
    3: 'NameError: unknown',
    4: 'LimitError: program',
    5: 'OverflowError:',
    6: 'ZeroDivisionError:',
    7: 'ValueError: exponent',
    8: 'ValueError: range',
    9: 'BytecodeError:',
    10: 'LimitError: instruction',
    11: 'AssertionError:',
    14: 'TypeError: function',
    15: 'TypeError: unsupported',
    16: 'IndexError:',
    17: 'KeyError:',
    23: 'ValueError: negative shift',
    24: 'ValueError: not enough',
    25: 'ValueError: too many',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--count', type=int, default=100)
    parser.add_argument('--seed', type=lambda x: int(x, 0), default=SEED)
    args = parser.parse_args()
    root = args.root.resolve()
    rng = random.Random(args.seed ^ 0xFACE)
    runtime = (root / 'out/evm/Cobra.runtime.bin').read_text().strip()
    compiler = (root / 'out/evm/CobraCompiler.runtime.bin').read_text().strip()
    override = {
        ACCOUNT: {'code': '0x' + runtime, 'stateDiff': {
            '0x' + word(0).hex(): '0x' + word(int(COMPILER, 16)).hex()}},
        COMPILER: {'code': '0x' + compiler},
    }
    with local_evm() as rpc, tempfile.TemporaryDirectory() as temp:
        request = script_requests(rpc)
        dest = Path(temp) / 'image.cob'
        signature = rpc('web3_sha3', '0x' + b'CobraError(uint8,uint256)'.hex())[:10]
        for i, (source, _) in enumerate(cases(args.count, args.seed)):
            built = subprocess.run([root / 'out/cobra', 'compile', '-', dest], input=source.encode(),
                                   capture_output=True, timeout=10)
            assert built.returncode == 0, (i, source, built.stderr)
            image = bytearray(dest.read_bytes())
            pos = rng.randrange(len(image))
            image[pos] ^= 1 << rng.randrange(8)
            dest.write_bytes(image)
            native = subprocess.run([root / 'out/cobra', 'run', dest], capture_output=True, timeout=15)
            try:
                evm = output(rpc('eth_call', request('executeRepr', image), 'latest', override))
            except RuntimeError as err:
                data = err.args[1]['data']
                assert data.startswith(signature) and len(data) == 138, (i, pos, err)
                code = int(data[10:74], 16)
                at = int(data[74:], 16)
                match = re.match(rb'instruction (\d+): (.*)', native.stderr)
                assert native.returncode == 1 and match and int(match[1]) == at, (i, pos, native, err)
                if code in FAULTS:
                    assert match[2].decode().startswith(FAULTS[code]), (i, pos, code, native.stderr)
            else:
                assert native.returncode == 0 and native.stdout == (evm + b'\n' if evm else b''), (i, pos, native, evm)
            dest.unlink()
        print(f'{args.count} seeded one-bit image mutations agree on native and EVM outcomes, seed {args.seed:#x}')


if __name__ == '__main__':
    main()
