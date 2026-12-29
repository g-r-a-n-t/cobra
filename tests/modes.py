"""Exercise actual constructor output on an isolated EVM, including delegation."""
from pathlib import Path

from evm_host import COMPILER, SENDER, account, local_evm, script_requests, word

OUT = Path(__file__).resolve().parents[1] / "out/evm"


def artifact(name):
    return (OUT / (name + ".bin")).read_text().strip()


def check_modes(rpc):
    state = {COMPILER: {"code": "0x" + artifact("CobraCompiler.runtime")}}
    request = script_requests(rpc)

    def deploy(name, sender, args=b""):
        tx = {"from": sender, "data": "0x" + artifact(name) + args.hex()}
        creation = rpc("debug_traceCall", tx, "latest",
                       {"tracer": "callTracer", "stateOverrides": state})
        assert "error" not in creation, creation.get("error")
        address, code = creation["to"], creation["output"]
        size = (len(code) - 2) // 2
        assert size <= 24576 and code.startswith("0x" + artifact(name + ".runtime"))
        gas = int(creation["gasUsed"], 16)
        print(f"{name} deployed {size:,} bytes including immutables ({24576 - size:,} remaining), {gas:,} gas")
        state[address] = {"code": code}
        return address

    shared = deploy("CobraShared", account(0xdead), word(int(COMPILER, 16)))
    owned = deploy("CobraExecutor", SENDER)
    # Check executable bytes only, skipping PUSH constants and constructor data.
    code = bytes.fromhex(artifact("CobraShared.runtime"))
    pc = 0
    while pc < len(code):
        op = code[pc]
        assert op not in (0x54, 0x55, 0x5c, 0x5d), ("storage opcode", pc)
        pc += 1 + (op - 0x5f if 0x60 <= op <= 0x7f else 0)

    def proxy(implementation):
        # EIP-1167 forwards calldata by DELEGATECALL and bubbles failures.
        return {"code": "0x363d3d373d3d3d363d73" + implementation[2:] +
                "5af43d82803e903d91602b57fd5bf3",
                "state": {"0x" + word(0).hex(): "0x" + word(0xfeed).hex()}}

    host, wrong_host, target = account(0x7011), account(0x7012), account(0x7013)
    state[host] = proxy(shared)
    state[wrong_host] = proxy(owned)
    # Nonempty calldata records CALLER in slot zero. Empty calldata reads it.
    state[target] = {"code": "0x3615600957335f55005b5f545f5260205ff3"}

    def selector(name):
        return rpc("web3_sha3", "0x" + name.encode().hex())[:10]

    def invoke(to, source, *, compiled=False, builder=False, sender=SENDER, inputs=None):
        script = source.encode()
        if compiled:
            tx = {**request("compile", script), "to": COMPILER}
            encoded = bytes.fromhex(rpc("eth_call", tx, "latest", state)[2:])
            script = encoded[64:64 + int.from_bytes(encoded[32:64], "big")]
        data = request("evalRepr", script, [int(target, 16)] if inputs is None else inputs)["data"]
        method = "executeReprWithArgs" if compiled else "evalReprWithArgs"
        if builder:
            method = "buildCall" if compiled else "buildCallFromSource"
        elif to in (owned, wrong_host):
            assert compiled
            method = "execute"
        return {"to": to, "from": sender, "data": selector(method + "(bytes,int256[])") + data[10:]}

    def check(cases):
        block = {"stateOverrides": state, "calls": [tx for tx, _ in cases]}
        rows = rpc("eth_simulateV1", {"blockStateCalls": [block]}, "latest")[0]["calls"]
        for i, ((tx, expected), row) in enumerate(zip(cases, rows, strict=True)):
            success = int(row["status"], 16)
            data = bytes.fromhex(row["returnData"][2:])
            if expected is None:
                ok = not success
            elif callable(expected):
                ok = not success and expected(data)
            elif isinstance(expected, int):
                ok = not success and data[:36].hex() == selector("CobraError(uint8,uint256)")[2:] + word(expected).hex()
            else:
                if isinstance(expected, str):
                    b = expected.encode()
                    expected = word(32) + word(len(b)) + b + bytes(-len(b) % 32)
                ok = success and data == expected
            assert ok, (i, tx["to"], expected, row)

    read = {"to": target, "from": SENDER, "data": "0x"}
    effect = "ok, _ = raw_call(msg.args[0], bytes.from_hex('01'))\nassert ok\n"
    plan = "(msg.args[0], 25, bytes.from_hex('00ff'))"
    result = word(int(target, 16)) + word(25) + word(96) + word(2) + b"\x00\xff" + bytes(30)
    for compiled in (False, True):
        def run(to, source, builder=False):
            return invoke(to, source, compiled=compiled, builder=builder)

        check([
            (run(shared, "msg.sender, self.address"), str((int(SENDER, 16), int(shared, 16)))),
            (run(host, "msg.sender, self.address"), str((int(SENDER, 16), int(host, 16)))),
            (run(shared, plan, True), result),
            (run(host, plan, True), result),
            (run(shared, effect + "1"), 26),
            (run(host, effect + plan, True), 26),
            (run(shared, "if False:\n    " + effect.splitlines()[0] + "\n1"), 26),
            (run(host, "if False:\n    state.x = 2\n1"), 28),
            (run(shared, "state.x"), 28),
            (run(host, "state.x"), 28),
            (run(shared, "raw_staticcall(msg.args[0], bytes.from_hex('01'))[0]"), "False"),
            (run(host, effect + "assert False"), 11),
            (read, word(0)),
            (run(host, effect + "1"), "1"),
            (read, word(int(host, 16))),
        ])

    def own(source, **kwargs):
        return invoke(owned, source, compiled=True, **kwargs)

    check([
        (own("state.n = 7\nstate.n"), "7"),
        (own("state.n = 8", sender=account(123)), None),
        (invoke(wrong_host, "1", compiled=True), None),
        (own(effect + "state.n += 1\nassert False"), None),
        (read, word(0)),
        (own("state.n"), "7"),
        (own(effect + "state.n += 1\nstate.n"), "8"),
        (read, word(int(owned, 16))),
        (own("state.n"), "8"),
    ])
    check_vault_move(rpc, request, state, owned, own, selector, check)
    # Model a contract owner forwarding calldata to its executor and returning
    # CALL's success bit. The nested request has the right owner, so only the
    # busy flag prevents it from changing a field during the outer execution.
    state[SENDER] = {"code": "0x365f5f375f5f365f5f73" + owned[2:] + "5af15f5260205ff3"}

    def relay(source):
        return {**own(source), "to": SENDER, "from": account(0xbeef)}

    inner = relay("state.n += 1")
    data = inner["data"][2:]
    encoded = " + ".join(f"bytes.from_hex('{data[i:i+160]}')" for i in range(0, len(data), 160))
    outer = relay(f"ok, reply = raw_call(msg.sender, {encoded})\nassert ok and abi.uint(reply, 0) == 0")
    check([
        (inner, word(1)),
        (outer, word(1)),
        (relay("assert state.n == 1"), word(1)),
        (inner, word(1)),
        (relay("assert state.n == 2"), word(1)),
    ])
    print("Shared permissions, typed call plans, delegated identity and owned rollback passed")


def check_vault_move(rpc, request, state, owned, own, selector, check):
    """Replay one program with different redemption payouts, then inspect all balances."""
    fixture = (OUT.parent / "fixtures/VaultFixture.runtime.bin").read_text().strip()
    token, source, preferred, backup = range(0x8001, 0x8005)
    for address in (token, source, preferred, backup):
        state[account(address)] = {"code": "0x" + fixture}

    def call(address, signature, *words):
        return {"to": account(address), "from": SENDER,
                "data": selector(signature) + "".join(word(n).hex() for n in words)}

    def seed(address, holder, balance, rate=1, cap=1000):
        return call(address, "seed(address,address,uint256,uint256,uint256)",
                    token, holder, balance, rate, cap), b""

    owner = int(owned, 16)
    script = (OUT.parents[1] / "examples/move_vault.cobra").read_text()
    # Map the executor's failing instruction back to the exact source line.
    compiled = request("compile", script.encode())
    tx = {**compiled, "to": COMPILER, "data": selector("assemble(bytes)") + compiled["data"][10:]}
    encoded = bytes.fromhex(rpc("eth_call", tx, "latest", state)[2:])
    packet = encoded[64:64 + int.from_bytes(encoded[32:64], "big")]
    offsets = packet[2 + int.from_bytes(packet[:2], "big"):]

    def fails_share_floor(data):
        prefix = selector("CobraRawError(uint8,uint256)")[2:] + word(11).hex()
        if len(data) != 68 or data[:36].hex() != prefix:
            return False
        i = int.from_bytes(data[36:], "big") * 2
        at = int.from_bytes(offsets[i:i + 2], "big")
        return script[at:].startswith("assert minted >= minimum")

    move = own(script, inputs=[source, preferred, backup, 50, 100, 140, 4102444800])
    # The same 50 shares can pay 100, 150, or 50 assets. The last case
    # reaches the preferred deposit but fails the final share floor.
    for payout, destination in [(2, preferred), (3, backup), (1, None)]:
        amount = 50 * payout
        moved = amount if destination else 0
        cases = [
            seed(token, source, 500), seed(token, owner, 7),
            seed(source, owner, 60, rate=payout),
            seed(preferred, owner, 3, cap=100), seed(backup, owner, 4),
            (move, str((destination, amount, amount)) if destination else fails_share_floor),
            (call(token, "balanceOf(address)", owner), word(7)),
            (call(token, "balanceOf(address)", source), word(500 - moved)),
            (call(source, "balanceOf(address)", owner), word(10 if moved else 60)),
        ]
        for vault, prior in [(preferred, 3), (backup, 4)]:
            received = amount if vault == destination else 0
            cases.extend([
                (call(token, "balanceOf(address)", vault), word(received)),
                (call(vault, "balanceOf(address)", owner), word(prior + received)),
                (call(token, "allowance(address,address)", owner, vault), word(0)),
            ])
        check(cases)
    print("Vault move chose both routes and rolled back a below-minimum deposit")


if __name__ == "__main__":
    with local_evm() as rpc:
        check_modes(rpc)
