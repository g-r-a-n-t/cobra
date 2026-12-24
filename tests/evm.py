"""Check programs and measure transaction gas on a private, ephemeral Anvil."""
from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from differential import ROOT, amounts, assignment_cases, expressions, invoke, loop_cases, unpack_cases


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
    compiler = (ROOT / "out/evm/CobraCompiler.runtime.bin").read_text().strip()
    for name, code in (("Cobra", runtime), ("CobraCompiler", compiler)):
        size = len(bytes.fromhex(code))
        print(f"{name} runtime {size:,} bytes ({24_576 - size:,} bytes remaining)")
        assert size <= 24_576, name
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

        def compile_image(src):
            encoded = call("compile", src)
            return encoded[64:64 + int.from_bytes(encoded[32:64], "big")]

        def gas_used(tx, expected_runtime=None):
            trace = rpc("debug_traceCall", tx, "latest",
                        {"tracer": "callTracer", "stateOverrides": override})
            assert "error" not in trace, trace.get("error")
            if expected_runtime is not None:
                assert trace["type"] == "CREATE" and trace["output"] == "0x" + expected_runtime
            return int(trace["gasUsed"], 16)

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
        for index, (text, expected) in enumerate(loop_cases(), start=1):
            check(text, expected)
        print(f"{index} loop cases agree on the EVM")
        for index, (text, expected) in enumerate(assignment_cases(), start=1):
            check(text, expected)
        print(f"{index} arithmetic assignments agree with Python on the EVM")
        for index, (text, expected) in enumerate(unpack_cases(), start=1):
            check(text, expected)
        print(f"{index} unpacking cases agree on the EVM")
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

        nested = b"1 if 0 else " * 17 + b"42"
        fault("compile", nested, 4, nested.rindex(b"0"))
        for keyword in (b"break", b"continue"):
            invalid = b"if False:\n    " + keyword
            fault("compile", invalid, 1, invalid.index(keyword))
        for op, rhs, code in ((b"//=", b"0", 6), (b"%=", b"0", 6), (b"**=", b"-1", 7)):
            text = b"state.n=2\nstate.n " + op + b" " + rhs
            fault("eval", text, code, text.index(op))
        for op, count, code in ((b"<<=", b"255", 5), (b"<<=", b"-1", 23), (b">>=", b"-1", 23)):
            text = b"state.mask=1\nstate.mask " + op + b" " + count
            fault("eval", text, code, text.index(op))
        # An unconditional jump skips the instruction. Its invalid operand
        # must still fail during image validation, before the VM runs.
        for tag in range(53, 59):
            fault("execute", b"CB\x01\x00\x06\x00\x02" + bytes([tag, 0, 1]), 9, 1)
        for row, code in ((b"4", 15), (b"[1]", 24), (b"1, 2, 3", 25)):
            fault("eval", b"a, b = " + row, code, 5)
        fault("eval", b"a, (b, c) = 1, [2]", 24, 3)
        fault("eval", b"for a,b in [(1,2),(3,)]:\n  a", 24, 0)
        # Invalid tuple, unpack and reverse widths are rejected even if skipped.
        for tag, width in ((59, 0), (59, 1), (60, 0), (60, 1), (59, 65), (60, 65), (61, 65)):
            fault("execute", b"CB\x01\x00\x06\x00\x02" + bytes([tag, 0, width]), 9, 1)
        # Leave one caller value below the frame. A callee with one value
        # cannot reverse or pack two, or unpack the caller's value.
        prefix = b"CB\x01\x00" + bytes([0, 0, 9, 35, 0, 3, 14, 0, 0, 34, 0, 0])
        for tag in (60, 61):
            fault("execute", prefix + bytes([0, 0, 1, tag, 0, 2, 36, 0, 0]), 9, 5)
        fault("execute", prefix + bytes([59, 0, 2, 36, 0, 0]), 9, 4)
        fault("eval", b"7 // 0", 6, 2)
        fault("eval", b"[1]", 15, 0)
        fault("eval", b"(1, 2)", 15, 1)  # First emitted instruction is the literal 1.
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
        visits = check((ROOT / "examples/check_in.cobra").read_text(), 1)
        assert call("preview", visits) == call("commit", visits) == word(1) + word(1)
        print("EVM context, account inspection, units and rounding agree")

        token = account(0x1001)
        swap = (ROOT / "examples/swap_check.cobra").read_text()
        # A shortfall of one base unit should stop the script at the corresponding assertion.
        for balance, allowance, assertion in [(25_499_999, 25_500_000, "balance_of"),
                                              (25_500_000, 25_499_999, "approved")]:
            override[token] = responder(rpc, {
                "decimals()": 6, "balanceOf(address)": balance, "allowance(address,address)": allowance,
            })
            fault("eval", swap.encode(), 11, swap.index("assert erc20." + assertion))

        override[token] = responder(rpc, {
            "decimals()": 6, "totalSupply()": 10**14, "balanceOf(address)": 25_500_000,
            "allowance(address,address)": 2**256 - 1, "ownerOf(uint256)": int(SENDER, 16),
            "balanceOf(address,uint256)": 42,
        })
        second = account(0x1002)
        override[second] = responder(rpc, {"decimals()": 2, "balanceOf(address)": 35})
        # Bits 0 and 2 have balances. Bit 1 is an address without code.
        mask = (ROOT / "examples/token_mask.cobra").read_text()
        image = check(mask, 0b101)
        saved = override[second]
        override[second] = responder(rpc, {"balanceOf(address)": 0})
        assert call("execute", image) == word(1) + word(0b001)
        override[second] = saved
        # Skip the address without code, then a balance below one token.
        funded = (ROOT / "examples/first_funded.cobra").read_text()
        check(funded, 0x1001)
        check(funded.replace("0x1001", "0x1002"), 0)
        # A later contract reverts on every read. A successful break skips it.
        override[account(0x1006)] = {"code": "0x5f5ffd"}
        check(funded.replace("0x1002, 0x1001", "0x1001, 0x1006"), 0x1001)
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
        # Until the contract exists the call would fail. Replay the very
        # same image once code appears, then check offsets on a failed read.
        guarded = "erc20.balance_of(0x1003, msg.sender) if 0x1003.has_code else 0"
        image = check(guarded, 0)
        override[account(0x1003)] = responder(rpc, {"balanceOf(address)": 42})
        assert call("execute", image) == word(1) + word(42)
        del override[account(0x1003)]
        for text in (b"1 + erc20.decimals(0x1003) if True else 0",
                     b"0 if False else erc20.decimals(0x1003)",
                     b"1 if erc20.decimals(0x1003) else 0"):
            fault("eval", text, 22, text.index(b"erc20"))
        fault("eval", b"erc721.owner_of(0x1002, 7)", 22, 0)
        fault("eval", b"1 + erc20.decimals(0x1003)", 22, 4)
        fault("eval", b"1 + 0.1 wei", 18, 5)
        fault("eval", b"address(2**160)", 20, 0)
        fault("eval", b"muldiv(1, 2, 0)", 6, 0)
        fault("execute", b"CB\x01\x00\x34\xff\xff", 9, 0)
        fixture = account(0x1004)
        # Check both sides of each reflected return-width boundary. Token IDs
        # occupy either ABI input slot and can be wider than an address.
        override[fixture] = responder(rpc, {
            "decimals()": 255, "ownerOf(uint256)": 2**160 - 1,
            "balanceOf(address,uint256)": 2**200,
        })
        check("erc20.decimals(0x1004)", 255)
        check("erc721.owner_of(0x1004, 2**200)", 2**160 - 1)
        check("erc1155.balance_of(0x1004, 1, 2**200)", 2**200)
        override[fixture] = responder(rpc, {"decimals()": 256, "ownerOf(uint256)": 2**160})
        fault("eval", b"erc20.decimals(0x1004)", 22, 0)
        fault("eval", b"erc721.owner_of(0x1004, 1)", 22, 0)
        read = b"erc20.total_supply(0x1004)"
        # Short, long, reverting, and state-writing callees all fail. A
        # commit must still use STATICCALL for the external token read.
        script = compile_image(read)
        for code in ("601f5ff3", "60405ff3", "5f5ffd", "60015f5560205ff3"):
            override[fixture] = {"code": "0x" + code}
            fault("eval", read, 22, 0)
            fault("commit", script, 22, 1)
        print("Token selectors, approval checks and failed reads agree")

        # A later nested unpack can fail after the first field was assigned.
        # The next call must still see both original values.
        seed = check("state.x,state.y=1,2\n10*state.x+state.y", 12)
        partial = compile_image(b"state.x,(a,state.y)=8,[9]")
        swap_fields = check("state.x,state.y=state.y,state.x\n10*state.x+state.y", 0)
        block = {"stateOverrides": override,
                 "calls": [request("commit", image) for image in (seed, partial, swap_fields)]}
        result = rpc("eth_simulateV1", {"blockStateCalls": [block]}, "latest")
        original, failed, swapped = result[0]["calls"]
        assert [int(c["status"], 16) for c in result[0]["calls"]] == [1, 0, 1]
        assert original["returnData"] == "0x" + (word(1) + word(12)).hex()
        assert failed["returnData"].startswith(signature + word(24).hex())
        assert swapped["returnData"] == "0x" + (word(1) + word(21)).hex()
        print("Failed nested unpacking preserves previously committed fields")

        print("Osaka gas used, including transaction overhead")
        for contract, args, expected in [("CobraCompiler", "", compiler),
                                         ("Cobra", word(int(COMPILER, 16)).hex(), runtime)]:
            init = (ROOT / f"out/evm/{contract}.bin").read_text().strip()
            cost = gas_used({"from": SENDER, "data": "0x" + init + args}, expected)
            print(f"deploy {contract}: {cost:,}")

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
            ("swap check", swap, 497_500_000_000_000_000),
            ("first funded", funded, 0x1001),
            ("net quotes (repr)", (ROOT / "examples/net_quotes.cobra").read_text(),
             ("B", "0.499250250000000000", "0.000249750000000000")),
            ("token mask", mask, 0b101),
            ("routes (repr)", (ROOT / "examples/compare_routes.cobra").read_text(),
             ["two hops", "direct", "direct"]),
            ("split (repr)", (ROOT / "examples/split.cobra").read_text(),
             ["33.333334", "33.333333", "33.333333"]),
            ("fees (repr)", (ROOT / "examples/fees.cobra").read_text(),
             {"fee": "0.000075000000000000", "net": "0.024925000000000000"}),
            ("portfolio (repr)", (ROOT / "examples/portfolio.cobra").read_text(),
             {token: "25.500000", second: "0.35"}),
        ]:
            image = check(text, expected)
            src = text.encode()
            suffix = "" if isinstance(expected, int) else "Repr"
            compile_cost = gas_used(request("compile", src))
            source_cost = gas_used(request("eval" + suffix, src))
            image_cost = gas_used(request("execute" + suffix, image))
            print(f"{name:20} {compile_cost:10,} {source_cost:9,} {image_cost:9,}")

        # Replay the README check-ins, carrying storage forward across three blocks.
        start = int(latest["timestamp"], 16) + 12
        alice = request("commit", visits)
        bob = {**alice, "from": account(0x2001)}
        blocks = [
            {"blockOverrides": {"time": hex(start)}, "stateOverrides": override,
             "calls": [request("preview", visits), alice]},
            {"blockOverrides": {"time": hex(start + 1)}, "calls": [alice, bob]},
            {"blockOverrides": {"time": hex(start + 86400)}, "calls": [alice]},
        ]
        simulation = rpc("eth_simulateV1", {"blockStateCalls": blocks}, "latest")
        calls = [call for block in simulation for call in block["calls"]]
        assert [int(c["status"], 16) for c in calls] == [1, 1, 0, 1, 1]
        preview, first, early, other, next_day = calls
        assert preview["returnData"] == other["returnData"] == first["returnData"]
        assert early["returnData"].startswith(signature + word(11).hex())  # AssertionError
        for label, result, count in [("first", first, 1), ("next day", next_day, 2)]:
            assert bytes.fromhex(result["returnData"][2:]) == word(1) + word(count)
            print(f"check-in commit ({label}): {int(result['gasUsed'], 16):,}")


if __name__ == "__main__":
    main()
