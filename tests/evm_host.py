"""An isolated Anvil instance, fixed token replies and Solidity calldata for Cobra."""
from contextlib import contextmanager
import http.client
import json
import os
import socket
import subprocess
import time


ACCOUNT = "0x" + "12" * 20
COMPILER = "0x" + "56" * 20
SENDER = "0x" + "34" * 20


@contextmanager
def local_evm(fork_url=None, block=None):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    cmd = [os.environ.get("ANVIL", "anvil"), "--host", "127.0.0.1", "--port", str(port), "--quiet",
           "--accounts", "0", "--no-mining", "--disable-default-create2-deployer"]
    if fork_url:
        cmd += ["--fork-url", fork_url]
        if block is not None:
            cmd += ["--fork-block-number", str(block)]
    else:
        cmd += ["--timestamp", "1700000000", "--hardfork", "osaka"]
    with subprocess.Popen(cmd) as process:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=120 if fork_url else 10)
        try:
            for _ in range(1500 if fork_url else 150):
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


def account(n):
    return f"0x{n:040x}"


def responder(rpc, methods):
    """Build a local fixture independent of the Fe ABI. Unknown selectors revert."""
    code = bytearray()
    for signature, value in methods.items():
        selector = rpc("web3_sha3", "0x" + signature.encode().hex())[2:10]
        # if calldata[0:4] != selector, skip the constant return
        test = bytes.fromhex("5f3560e01c63" + selector + "1415")
        values = value if isinstance(value, tuple) else (value,)
        assert 1 <= len(values) <= 7
        if len(values) == 1:
            # Preserve the single-word benchmark fixture byte for byte.
            reply = b"\x7f" + word(values[0] % 2**256) + bytes.fromhex("5f5260205ff3")
        else:
            reply = bytearray()
            for i, item in enumerate(values):
                reply += b"\x7f" + word(item % 2**256) + bytes([0x60, 32*i, 0x52])
            reply += bytes([0x60, 32*len(values), 0x5f, 0xf3])
        dest = len(code) + len(test) + 4 + len(reply)
        code += test + b"\x61" + dest.to_bytes(2, "big") + b"\x57" + reply + b"\x5b"
    return {"code": "0x" + code.hex() + "5f5ffd"}


def script_requests(rpc):
    """Encode the original byte methods and their int256[] variants independently of Fe."""
    selectors = {name: rpc("web3_sha3", "0x" + (name + "(bytes)").encode().hex())[:10]
                 for name in ("compile", "eval", "execute", "evalRepr", "executeRepr", "preview", "commit")}

    for name in ("eval", "execute", "evalRepr", "executeRepr", "preview", "commit"):
        method = name + "WithArgs"
        signature = (method + "(bytes,int256[])").encode()
        selectors[method] = rpc("web3_sha3", "0x" + signature.hex())[:10]

    def request(name, data, inputs=None):
        payload = word(len(data)) + data + bytes(-len(data) % 32)
        if inputs is None:
            args = word(32) + payload
        else:
            name += "WithArgs"
            words = b"".join(x.to_bytes(32, "big", signed=True) for x in inputs)
            args = word(64) + word(64 + len(payload)) + payload + word(len(inputs)) + words
        return {"to": ACCOUNT, "from": SENDER, "data": selectors[name] + args.hex()}

    return request
