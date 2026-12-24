"""Run Cobra source against a local, read-only view of a remote chain."""
import argparse
import os
from pathlib import Path
import sys

from tests.evm_host import ACCOUNT, COMPILER, account, local_evm, script_requests, word


def runtime(contract):
    path = Path(__file__).resolve().parent / "out" / "evm" / (contract + ".runtime.bin")
    if not path.exists():
        raise SystemExit(f"Missing {path.name}. Run make evm first.")
    return "0x" + path.read_text().strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--block", type=int, help="block number, defaults to the fork tip")
    parser.add_argument("--sender", type=lambda s: int(s, 0), default=0, help="simulated msg.sender")
    parser.add_argument("source", type=Path)
    parser.add_argument("args", nargs="*", type=lambda s: int(s, 0), help="integer or 0x-prefixed msg.args")
    args = parser.parse_args()
    url = os.environ.get("FORK_RPC_URL")
    if not url:
        parser.error("set FORK_RPC_URL to your Ethereum RPC endpoint")
    if len(args.args) > 64 or any(not -(2**255) <= x < 2**255 for x in args.args):
        parser.error("expected at most 64 signed int256 arguments")
    if not 0 <= args.sender < 2**160 or (args.block is not None and args.block < 0):
        parser.error("invalid sender or block number")
    source = args.source.read_bytes()
    overrides = {
        ACCOUNT: {"code": runtime("Cobra"), "stateDiff": {"0x"+word(0).hex(): "0x"+word(int(COMPILER, 16)).hex()}},
        COMPILER: {"code": runtime("CobraCompiler")},
    }
    local = Path.home() / ".local/bin/anvil"
    if local.is_file():
        os.environ.setdefault("ANVIL", str(local))
    with local_evm(url, args.block) as rpc:
        height = int(rpc("eth_blockNumber"), 16)
        chain = int(rpc("eth_chainId"), 16)
        print(f"Local fork of chain {chain} at block {height}", file=sys.stderr)
        tx = script_requests(rpc)("evalRepr", source, args.args)
        tx["from"] = account(args.sender)
        try:
            data = rpc("eth_call", tx, "latest", overrides)
        except RuntimeError as exc:
            error = exc.args[1]
            reply = error.get("data", "")
            if isinstance(reply, str) and reply.startswith("0xfc5ec2c0") and len(reply) == 138:
                code, at = int(reply[10:74], 16), int(reply[74:], 16)
                line = source[:at].count(b"\n") + 1
                column = at - source.rfind(b"\n", 0, at)
                raise SystemExit(f"{args.source}:{line}:{column} CobraError {code}") from None
            raise SystemExit(error.get("message", "RPC failure")) from None
        raw = bytes.fromhex(data[2:])
        size = int.from_bytes(raw[32:64], "big")
        if raw[:32] != word(32) or len(raw) != 64 + size + (-size % 32):
            raise SystemExit("Invalid Cobra reply")
        print(raw[64:64+size].decode())


if __name__ == "__main__":
    main()
