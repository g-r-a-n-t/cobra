"""Test the compiled runtime via local eth_call overrides. No chain writes."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from differential import ROOT, expressions, invoke


ACCOUNT = "0x" + "12" * 20
COMPILER = "0x" + "56" * 20
SENDER = "0x" + "34" * 20


@contextmanager
def local_evm():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    cmd = [os.environ.get("ANVIL", "anvil"), "--host", "127.0.0.1", "--port", str(port), "--quiet",
           "--accounts", "0", "--hardfork", "osaka", "--no-mining",
           "--disable-default-create2-deployer"]
    with subprocess.Popen(cmd) as process:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError("Local Anvil exited during startup")
                try:
                    connection.connect()
                    break
                except OSError:
                    time.sleep(0.02)
            else:
                raise TimeoutError("Anvil did not become ready")

            def rpc(method, *params):
                data = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params))
                connection.request("POST", "/", data, {"Content-Type": "application/json"})
                reply = json.load(connection.getresponse())
                if "error" in reply:
                    raise RuntimeError(method, reply["error"])
                return reply["result"]

            yield rpc
        finally:
            connection.close()
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()


def word(n):
    return n.to_bytes(32, "big")


def main():
    runtime = (ROOT / "out/evm/Cobra.runtime.bin").read_text().strip()
    size = len(bytes.fromhex(runtime))
    print(f"Cobra runtime {size:,} bytes")
    assert size <= 24576
    compiler = (ROOT / "out/evm/CobraCompiler.runtime.bin").read_text().strip()
    print(f"CobraCompiler runtime {len(bytes.fromhex(compiler)):,} bytes")
    assert len(bytes.fromhex(compiler)) <= 24576
    # Constructor sets the compiler address in storage slot 0.
    override = {
        ACCOUNT: {"code": "0x" + runtime, "stateDiff": {
            "0x" + word(0).hex(): "0x" + word(int(COMPILER, 16)).hex()}},
        COMPILER: {"code": "0x" + compiler},
    }
    with local_evm() as rpc, tempfile.TemporaryDirectory() as tmp:
        selectors = {name: rpc("web3_sha3", "0x" + (name + "(bytes)").encode().hex())[:10]
                     for name in ("compile", "eval", "execute", "evalRepr", "executeRepr", "preview", "commit")}

        def request(name, data):
            args = word(32) + word(len(data)) + data + bytes(-len(data) % 32)
            return {"to": ACCOUNT, "from": SENDER, "data": selectors[name] + args.hex()}

        def call(name, data):
            response = rpc("eth_call", request(name, data), "latest", override)
            return bytes.fromhex(response[2:])

        def gas(name, data):
            return int(rpc("eth_estimateGas", request(name, data), "latest", override), 16)

        def check(text, expected):
            src = text.encode()
            native = Path(tmp) / "program.cob"
            invoke("compile", "-", native, stdin=text)
            image = native.read_bytes()
            native.unlink()
            encoded = call("compile", src)
            assert encoded == word(32) + word(len(image)) + image + bytes(-len(image) % 32), text
            if isinstance(expected, int):
                result = word(2 if isinstance(expected, bool) else 1) + expected.to_bytes(32, "big", signed=True)
                assert call("eval", src) == result, text
                assert call("execute", image) == result, text
            output = repr(expected).encode()
            display = word(32) + word(len(output)) + output + bytes(-len(output) % 32)
            assert call("evalRepr", src) == display, text
            assert call("executeRepr", image) == display, text
            return image

        for index, expression in enumerate(expressions(), start=1):
            # Generated test expressions only, never external input.
            check(expression, eval(expression))
        print(f"{index} expressions agree on native and EVM bytecode, eval and execute")
        check("msg.sender", int(SENDER, 16))
        check("self.address", int(ACCOUNT, 16))
        print("EVM caller and contract identity agree")
        counter = check((ROOT / "examples/counter.cobra").read_text(), 3)
        check((ROOT / "examples/scores.cobra").read_text(), ["Ada", "Sol"])
        assert call("preview", counter) == call("commit", counter) == word(1) + word(3)
        # These eth_calls are independent simulations. The Fe EVM test
        # exercises actual storage across calls, including a second caller.
        print("Account entry points agree on an empty state")
        signature = rpc("web3_sha3", "0x" + b"CobraError(uint8,uint256)".hex())[:10]

        def fault(name, data, code, offset):
            try:
                call(name, data)
            except RuntimeError as err:
                actual = err.args[1]["data"]
                assert actual == signature + (word(code) + word(offset)).hex(), actual
            else:
                raise AssertionError("expected CobraError")

        fault("eval", b"7 // 0", 6, 2)
        fault("eval", b"[1]", 15, 0)
        fault("evalRepr", b"[1][1]", 16, 3)
        fault("evalRepr", b"{}['x']", 17, 2)
        fault("evalRepr", b"'abc'[::0]", 8, 5)
        fault("compile", b"if True:\n1", 2, 9)
        fault("execute", b"CB\x01\x00\xff\x00\x00", 9, 0)
        fault("execute", b"CB\x01\x00\x06\x00\x00", 10, 0)
        print("Contract error codes and byte offsets agree")
        print("Osaka gas estimates, including transaction overhead")
        print("program                 compile      eval   execute")
        for name, text, expected in [
            ("arithmetic", "6 * 7", 42),
            ("sum", "sum(range(100))", 4950),
            ("squares", (ROOT / "examples/squares.cobra").read_text(), 165),
            ("factorial", (ROOT / "examples/factorial.cobra").read_text(), 3628800),
        ]:
            image = check(text, expected)
            src = text.encode()
            print(f"{name:20} {gas('compile', src):10,} {gas('eval', src):9,} {gas('execute', image):9,}")


if __name__ == "__main__":
    main()
