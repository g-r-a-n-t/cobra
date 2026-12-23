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

from differential import ROOT, amounts, expressions, invoke


ACCOUNT = "0x" + "12" * 20
COMPILER = "0x" + "56" * 20
SENDER = "0x" + "34" * 20


@contextmanager
def local_evm():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    cmd = [os.environ.get("ANVIL", "anvil"), "--host", "127.0.0.1", "--port", str(port), "--quiet",
           "--accounts", "0", "--timestamp", "1700000000", "--hardfork", "osaka", "--no-mining",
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


def account(n):
    return f"0x{n:040x}"


def responder(rpc, methods):
    """Build a local fixture independent of the Fe ABI. Unknown selectors revert."""
    code = bytearray()
    for signature, value in methods.items():
        selector = rpc("web3_sha3", "0x" + signature.encode().hex())[2:10]
        # if calldata[0:4] != selector, skip the constant return
        test = bytes.fromhex("5f3560e01c63" + selector + "1415")
        reply = b"\x7f" + word(value) + bytes.fromhex("5f5260205ff3")
        dest = len(code) + len(test) + 4 + len(reply)
        code += test + b"\x61" + dest.to_bytes(2, "big") + b"\x57" + reply + b"\x5b"
    return {"code": "0x" + code.hex() + "5f5ffd"}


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
        for index, (expression, expected) in enumerate(amounts(), start=1):
            check(expression, expected)
        print(f"{index} exact amount and rounding cases agree on the EVM")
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

        # Context is supplied on each execution, never baked into the image.
        # Genesis header and eth_call timestamps can differ in Anvil.
        # Mine one empty block so all context comes from a known header.
        rpc("evm_setNextBlockTimestamp", 1700000012)
        rpc("evm_mine")
        latest = rpc("eth_getBlockByNumber", "latest", False)
        context = {
            "block.number": latest["number"],
            "block.timestamp": latest["timestamp"],
            "block.basefee": latest["baseFeePerGas"],
            "block.gaslimit": latest["gasLimit"],
            "chain.id": rpc("eth_chainId"),
        }
        for name, expected in context.items():
            check(name, int(expected, 16))
        override[SENDER] = {"balance": hex(3 * 10**18)}
        priced = request("eval", b"tx.gasprice")
        priced["gasPrice"] = hex(10**10)
        result = rpc("eth_call", priced, "latest", override)
        assert bytes.fromhex(result[2:]) == word(1) + word(10**10)
        check("self.address.has_code and not msg.sender.has_code", True)
        image = check("msg.sender.balance", 3 * 10**18)
        override[SENDER]["balance"] = hex(10**18)
        assert call("execute", image) == word(1) + word(10**18)
        check("[msg.sender, self.address][0].balance", 10**18)
        check("0.000000000000000001 ether + 1.5 gwei", 1500000001)
        check("2 weeks + 1 day + 0.5 hours", 1297800)
        check("muldiv_up(2**200, 2**100, 2**90 + 1)", -(-(2**300) // (2**90 + 1)))
        check("hex_address(msg.sender)", SENDER)
        check((ROOT / "examples/fees.cobra").read_text(),
              {"fee": "0.000075000000000000", "net": "0.024925000000000000"})
        visits = check((ROOT / "examples/check_in.cobra").read_text(), 1)
        assert call("preview", visits) == call("commit", visits) == word(1) + word(1)
        print("EVM context, account inspection, units and rounding agree")

        token = account(0x1001)
        override[token] = responder(rpc, {
            "decimals()": 6, "totalSupply()": 10**14, "balanceOf(address)": 25_500_000,
            "allowance(address,address)": 2**256 - 1, "ownerOf(uint256)": int(SENDER, 16),
            "balanceOf(address,uint256)": 42,
        })
        second = account(0x1002)
        override[second] = responder(rpc, {"decimals()": 2, "balanceOf(address)": 35})
        portfolio = (ROOT / "examples/portfolio.cobra").read_text()
        portfolio_image = check(portfolio, {token: "25.500000", second: "0.35"})
        check("erc20.total_supply(0x1001)", 10**14)
        exact = account(0x1005)
        override[exact] = responder(rpc, {"allowance(address,address)": 25_500_000})
        check("erc20.approved(0x1005, 1, 2, 25500000)", True)
        check("erc20.approved(0x1005, 1, 2, 25500001)", False)
        check("erc20.allowance(0x1005, 1, 2)", 25_500_000)
        check("erc721.owner_of(0x1001, 7)", int(SENDER, 16))
        check("erc1155.balance_of(0x1001, msg.sender, 42)", 42)
        check("erc721.balance_of(0x1001, msg.sender)", 25_500_000)
        fault("eval", b"erc20.allowance(0x1001, 1, 2)", 5, 0)
        fault("eval", b"erc20.decimals(0x1003)", 22, 0)
        fault("eval", b"erc721.owner_of(0x1002, 7)", 22, 0)
        fault("eval", b"1 + erc20.decimals(0x1003)", 22, 4)
        fault("eval", b"1 + 0.1 wei", 18, 5)
        fault("eval", b"address(2**160)", 20, 0)
        fault("eval", b"muldiv(1, 2, 0)", 6, 0)
        fault("execute", b"CB\x01\x00\x34\xff\xff", 9, 0)
        fixture = account(0x1004)
        override[fixture] = responder(rpc, {"decimals()": 256, "ownerOf(uint256)": 2**160})
        fault("eval", b"erc20.decimals(0x1004)", 22, 0)
        fault("eval", b"erc721.owner_of(0x1004, 1)", 22, 0)
        read = b"erc20.total_supply(0x1004)"
        # Short, long, reverting, and state-writing callees all fail. A
        # commit must still use STATICCALL for the external token read.
        encoded = call("compile", read)
        script = encoded[64:64 + int.from_bytes(encoded[32:64], "big")]
        for code in ("601f5ff3", "60405ff3", "5f5ffd", "60015f5560205ff3"):
            override[fixture] = {"code": "0x" + code}
            fault("eval", read, 22, 0)
            fault("commit", script, 22, 1)
        print("Token selectors, approval checks and failed reads agree")

        print("Osaka gas estimates, including transaction overhead")
        print("program                 compile      eval   execute")
        for name, text, expected in [
            ("arithmetic", "6 * 7", 42),
            ("sum", "sum(range(100))", 4950),
            ("squares", (ROOT / "examples/squares.cobra").read_text(), 165),
            ("factorial", (ROOT / "examples/factorial.cobra").read_text(), 3628800),
            ("fee", "bps(0.025 ether, 30)", 75_000_000_000_000),
            ("account", "msg.sender.balance", 10**18),
            ("token", "erc20.balance_of(0x1001, msg.sender)", 25_500_000),
            ("check allowance", (ROOT / "examples/check_allowance.cobra").read_text(), True),
        ]:
            image = check(text, expected)
            src = text.encode()
            print(f"{name:20} {gas('compile', src):10,} {gas('eval', src):9,} {gas('execute', image):9,}")

        src = portfolio.encode()
        print(f"{'portfolio (repr)':20} {gas('compile', src):10,} {gas('evalRepr', src):9,}"
              f" {gas('executeRepr', portfolio_image):9,}")


if __name__ == "__main__":
    main()
