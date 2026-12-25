"""Check programs and measure transaction gas on a private, ephemeral Anvil."""
import ast
from pathlib import Path
import tempfile

from differential import ROOT, amounts, assignment_cases, expressions, invoke, loop_cases, unpack_cases
from docs import snippets
from images import image_cases
from markets import arithmetic, markets
from evm_host import ACCOUNT, COMPILER, SENDER, account, local_evm, responder, script_requests, word


def check_commit_isolation(rpc, override, request, compile_image, signature):
    # Exercise two owners of the same key in a single simulated block. Each
    # rejected commit has already reached the store before the error occurs.
    def tx(method, image, owner=SENDER):
        return {**request(method, image), "from": owner}

    other = account(0x2001)
    seed = compile_image(b"state.n += 7\nstate.n")
    read = compile_image(b"state.n")
    preview = compile_image(b"state.n += 100\nstate.n")
    wrong_type = compile_image(b"state.n = 80\n[1]")
    # An extra literal leaves a nonempty stack at the end of a valid script.
    unfinished = seed + bytes([0, 0, 1])
    end = (len(unfinished) - 4 - 32 * unfinished[3]) // 3
    calls = [
        (tx("commit", seed), 7),
        (tx("preview", preview), 107),
        (tx("commit", wrong_type), (15, 0)),
        (tx("commit", unfinished), (9, end)),
        (tx("commit", preview, other), 100),
        (tx("execute", read), 0),
        (tx("preview", read), 7),
        (tx("commit", seed), 14),
        (tx("preview", read, other), 100),
    ]
    block = {"stateOverrides": override, "calls": [tx for tx, _ in calls]}
    results = rpc("eth_simulateV1", {"blockStateCalls": [block]}, "latest")[0]["calls"]
    for i, ((_, expected), result) in enumerate(zip(calls, results, strict=True)):
        success = isinstance(expected, int)
        data = ("0x" + (word(1) + word(expected)).hex() if success else
                signature + (word(expected[0]) + word(expected[1])).hex())
        assert int(result["status"], 16) == success and result["returnData"] == data, (i, result)
    print("Failed result and final stack checks preserve caller-specific state")


def main():
    runtime = (ROOT / "out/evm/Cobra.runtime.bin").read_text().strip()
    compiler = (ROOT / "out/evm/CobraCompiler.runtime.bin").read_text().strip()
    adapter = (ROOT / "out/evm/CobraVaultAdapter.runtime.bin").read_text().strip()
    trader = (ROOT / "out/evm/CobraTrader.runtime.bin").read_text().strip()
    executor = (ROOT / "out/evm/CobraExecutor.runtime.bin").read_text().strip()
    reader = (ROOT / "out/evm/CobraReader.runtime.bin").read_text().strip()
    for name, code in (("Cobra", runtime), ("CobraCompiler", compiler),
                       ("CobraVaultAdapter", adapter), ("CobraTrader", trader),
                       ("CobraExecutor", executor), ("CobraReader", reader)):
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
        request = script_requests(rpc)

        wallet = account(0x1271)
        reader_address = account(0x1272)
        override[reader_address] = {"code": "0x" + reader, "stateDiff": {
            "0x" + word(0).hex(): "0x" + word(int(COMPILER, 16)).hex()}}
        override[wallet] = responder(rpc, {
            "isValidSignature(bytes32,bytes)": int.from_bytes(bytes.fromhex("1626ba7e") + bytes(28), "big")})
        def reader_result(source, target):
            transaction = request("evalRepr", source, [int(target, 16)])
            transaction["to"] = reader_address
            response = rpc("eth_call", transaction, "latest", override)
            encoded = bytes.fromhex(response[2:])
            return encoded[64:64 + int.from_bytes(encoded[32:64], "big")]

        signature_source = (ROOT / "examples/erc1271_signature.cobra").read_bytes()
        assert reader_result(signature_source, wallet) == b"True"
        assert reader_result(signature_source, account(0)) == b"False"
        print("ERC-1271 example checks wallet replies through CobraReader")

        metadata_token = account(0x2020)
        override[metadata_token] = responder(rpc, {
            "name()": (32, 10, int.from_bytes(b"Mock Token".ljust(32, b"\0"), "big")),
            "symbol()": (32, 4, int.from_bytes(b"MOCK".ljust(32, b"\0"), "big")),
            "decimals()": 6,
        })
        metadata_source = (ROOT / "examples/erc20_metadata_bytes.cobra").read_bytes()
        metadata = reader_result(metadata_source, metadata_token)
        def escaped(data):
            return "".join(f"\\x{byte:02x}" for byte in data).encode()
        assert escaped(b"Mock Token") in metadata and escaped(b"MOCK") in metadata
        assert b"'decimals': 6" in metadata
        print("ERC-20 metadata example follows dynamic ABI replies through CobraReader")

        def reverter(payload):
            size = len(payload).to_bytes(2, "big")
            header = b"\x61" + size + b"\x61\x00\x0d\x5f\x39\x61" + size + b"\x5f\xfd"
            assert len(header) == 13
            return {"code": "0x" + (header + payload).hex()}

        reason = b"not available"
        error_selector = bytes.fromhex(rpc("web3_sha3", "0x" + b"Error(string)".hex())[2:10])
        failing = account(0x2021)
        override[failing] = reverter(error_selector + word(32) + word(len(reason))
                                     + reason + bytes(-len(reason) % 32))
        inspector = (ROOT / "examples/revert_inspector.cobra").read_bytes()
        error_result = reader_result(inspector, failing)
        assert b"'reason_bytes'" in error_result and escaped(reason) in error_result
        panic_selector = bytes.fromhex(rpc("web3_sha3", "0x" + b"Panic(uint256)".hex())[2:10])
        override[failing] = reverter(panic_selector + word(0x11))
        assert b"'panic_code': 17" in reader_result(inspector, failing)
        override[failing] = reverter(bytes.fromhex("deadbeef"))
        assert b"'revert_bytes'" in reader_result(inspector, failing)
        print("Revert inspector decodes reason, panic and unknown payloads")

        def call(name, data, inputs=None):
            response = rpc("eth_call", request(name, data, inputs), "latest", override)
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

        def check(text, expected, inputs=None):
            src = text.encode()
            native = Path(tmp) / "program.cob"
            invoke("compile", "-", native, stdin=text)
            image = native.read_bytes()
            native.unlink()
            encoded = call("compile", src)
            assert encoded == word(32) + word(len(image)) + image + bytes(-len(image) % 32), text
            if isinstance(expected, int):
                result = word(2 if isinstance(expected, bool) else 1) + expected.to_bytes(32, "big", signed=True)
                assert call("eval", src, inputs) == result, text
                assert call("execute", image, inputs) == result, text
            output = repr(expected).encode()
            display = word(32) + word(len(output)) + output + bytes(-len(output) % 32)
            assert call("evalRepr", src, inputs) == display, text
            assert call("executeRepr", image, inputs) == display, text
            return image

        documented = 0
        for where, source, expected in snippets():
            if expected is not None:
                try:
                    check(source, ast.literal_eval(expected))
                except (AssertionError, SyntaxError, ValueError) as err:
                    raise AssertionError(f"{where}: {err}") from err
                documented += 1
        print(f"{documented} documented results match EVM source and replay")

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

        def fault(name, data, code, offset, inputs=None):
            try:
                call(name, data, inputs)
            except RuntimeError as err:
                actual = err.args[1]["data"]
                assert actual == signature + (word(code) + word(offset)).hex(), actual
            else:
                raise AssertionError("expected CobraError")

        # The image does not depend on runtime arguments. Reuse it across
        # calls, including the old ABI whose input tuple stays empty.
        words = check("msg.args", ())
        for args in [[], [-2**255, 0, 2**255 - 1], list(range(64))]:
            assert check("msg.args", tuple(args), args) == words
        fault("execute", words, 4, 0, [1]*65)
        fault("eval", b"msg.args", 4, 0, [0]*65)
        # Argument bounds take precedence even when the payload is invalid.
        for method in ("eval", "evalRepr", "execute", "executeRepr", "preview", "commit"):
            fault(method, b"?", 4, 0, [0]*65)
        fault("eval", b"msg.args[1]", 16, 8, [1])
        delta = check("a,b=msg.args\na-b", -13, [3, 16])
        assert call("execute", delta, [300, 9]) == word(1) + word(291)
        fault("eval", b"a,b=msg.args", 24, 3, [1])
        check("msg.args[::2]", (1, 3), [1, 2, 3])
        # Preview must leave storage alone. A bad second commit must roll back.
        update = compile_image(b"state.n += msg.args[0]\nassert state.n >= 0\nstate.n")
        block = {"stateOverrides": override, "calls": [
            request("preview", update, [100]), request("commit", update, [7]),
            request("commit", update, [-8]), request("preview", update, [1])]}
        results = rpc("eth_simulateV1", {"blockStateCalls": [block]}, "latest")[0]["calls"]
        assert [int(c["status"], 16) for c in results] == [1, 1, 0, 1]
        assert results[2]["returnData"].startswith(signature + word(11).hex())
        for i, n in ((0, 100), (1, 7), (3, 8)):
            assert results[i]["returnData"] == "0x" + (word(1) + word(n)).hex()
        print("All six argument entry points agree on replay, limits and state rollback")

        check_commit_isolation(rpc, override, request, compile_image, signature)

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
        for tag in range(62, 67):
            fault("execute", b"CB\x01\x00\x06\x00\x02" + bytes([tag, 0, 1]), 9, 1)
        for operand in range(64):
            if operand not in {9, 10, 12, 13, 21, 22, 23} and not 24 <= operand <= 44:
                fault("execute", b"CB\x01\x00\x06\x00\x02" + bytes([67, 0, operand]), 9, 1)
        # Neither a dictionary method nor a fallible call can consume the caller's operand.
        for tag, operand in ((62, 0), (63, 0), (64, 0), (65, 0), (67, 9)):
            fault("execute", prefix + bytes([tag, 0, operand, 36, 0, 0]), 9, 4)
        fault("eval", b"d = {1: 2}\nd.get([1],0)", 15, 13)
        fault("eval", b"x = (\n  1\n  // 0\n)", 6, 12)
        fault("eval", b"7 // 0", 6, 2)
        fault("eval", b"[1]", 15, 0)
        fault("eval", b"(1, 2)", 15, 1)  # First emitted instruction is the literal 1.
        fault("evalRepr", b"[1][1]", 16, 3)
        fault("evalRepr", b"{}['x']", 17, 2)
        fault("evalRepr", b"'abc'[::0]", 8, 5)
        fault("compile", b"if True:\n1", 2, 9)
        fault("execute", b"CB\x01\x00\xff\x00\x00", 9, 0)
        fault("execute", b"CB\x01\x00\x06\x00\x00", 10, 0)
        for image, expected in image_cases():
            if isinstance(expected, int):
                assert call("execute", image) == word(1) + word(expected)
            else:
                fault("execute", image, *expected)
        print("Contract error codes, byte offsets and image boundaries agree")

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
        watch = (ROOT / "examples/token_watch.cobra").read_text()
        watch_args = [int(SENDER, 16), 0x1001, 0x1003, 0x1002]
        watch_image = check(watch, {token: 25_500_000, second: 35}, watch_args)
        assert check(watch, {second: 35}, [7, 0x1002]) == watch_image
        check(watch, {}, [7, 0x1003])
        for expression, expected in [
            ("erc20.try_decimals(0x1001)", 6),
            ("erc20.try_total_supply(0x1001)", 10**14),
            ("erc20.try_balance_of(0x1001, msg.sender)", 25_500_000),
            ("erc20.try_approved(0x1001, 1, 2, 3)", True),
            ("erc721.try_balance_of(0x1001, 2)", 25_500_000),
            ("erc721.try_owner_of(0x1001, 7)", int(SENDER, 16)),
            ("erc1155.try_balance_of(0x1001, 1, 42)", 42),
        ]:
            check(expression, (True, expected))
            fallback = False if isinstance(expected, bool) else 0
            check(expression.replace("0x1001", "0x1003"), (False, fallback))
        check("erc20.try_allowance(0x1001, 1, 2)", (False, 0))  # Above signed range.
        check("erc20.try_balance_of(0x1002, 1)", (True, 35))
        fault("eval", b"erc20.try_decimals(-1)", 20, 0)
        fault("eval", b"erc20.try_balance_of(1, 2**160)", 20, 0)
        fault("eval", b"erc20.try_balance_of(1, True)", 15, 0)
        print("Fallible reads distinguish failed token calls from valid balances")
        # Bits 0 and 2 have balances. Bit 1 is an address without code.
        mask = (ROOT / "examples/token_mask.cobra").read_text()
        image = check(mask, 0b101)
        saved = override[second]
        override[second] = responder(rpc, {"balanceOf(address)": 0})
        assert call("execute", image) == word(1) + word(0b001)
        check("erc20.try_balance_of(0x1002, 1)", (True, 0))
        assert check(watch, {token: 25_500_000}, watch_args) == watch_image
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
        check("erc20.try_allowance(0x1005, 1, 2)", (True, 25_500_000))
        check("erc20.try_approved(0x1005, 1, 2, 25500001)", (True, False))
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
        check("erc20.try_decimals(0x1004)", (False, 0))
        check("erc721.try_owner_of(0x1004, 1)", (False, 0))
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
            check("erc20.try_total_supply(0x1004)", (False, 0))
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

        arithmetic(check, fault)
        rows = markets(rpc, override, check, fault, int(latest["timestamp"], 16))

        print("Osaka gas used, including transaction overhead")
        for contract, args, expected in [("CobraCompiler", "", compiler),
                                         ("Cobra", word(int(COMPILER, 16)).hex(), runtime)]:
            init = (ROOT / f"out/evm/{contract}.bin").read_text().strip()
            cost = gas_used({"from": SENDER, "data": "0x" + init + args}, expected)
            print(f"deploy {contract}: {cost:,}")

        # Constructor checks that both addresses have code. Reuse the
        # fixture address here. No swaps run during this cost measurement.
        constructor = word(int(ACCOUNT, 16)) + word(int(COMPILER, 16))
        for contract, args, expected in (("CobraVaultAdapter", "", adapter),
                                         ("CobraTrader", constructor.hex(), trader)):
            init = (ROOT / f"out/evm/{contract}.bin").read_text().strip()
            cost = gas_used({"from": SENDER, "data": "0x" + init + args}, expected)
            print(f"optional {contract}: {cost:,}")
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

        compile_cost = gas_used(request("compile", watch.encode()))
        source_cost = gas_used(request("evalRepr", watch.encode(), watch_args))
        image_cost = gas_used(request("executeRepr", watch_image, watch_args))
        print(f"{'watch (repr)':20} {compile_cost:10,} {source_cost:9,} {image_cost:9,}")

        for name, text, image, args in rows:
            cost = gas_used(request("compile", text.encode()))
            source = gas_used(request("evalRepr", text.encode(), args))
            replay = gas_used(request("executeRepr", image, args))
            print(f"{name:20} {cost:10,} {source:9,} {replay:9,}")

        # Replay the documented check-ins, carrying storage forward across three blocks.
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
