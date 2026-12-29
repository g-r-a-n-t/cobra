"""Optional, pinned Ethereum fork. Only Anvil receives the Cobra code and simulated trades."""
from pathlib import Path
from tempfile import TemporaryDirectory
import ast
import os
import subprocess

from differential import ROOT
from evm_host import ACCOUNT, COMPILER, SENDER, account, local_evm, script_requests, word

BLOCK = 26_697_252
HASH = "0xbe04e1732098493881904bb425c703cfa103011437f053463c5cdc551437ed19"
FACTORY = 0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f
V3_POOL = 0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640
PAIR = 0xA478c2975Ab1Ea89e8196811F51A7B7Ade33eB11
WETH = 0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2
USDC = 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
DAI = 0x6B175474E89094C44Da98b954EedeAC495271d0F
VAULT = 0x83F20F44975D03b1b09e64809B757c47f942BEeA
FEED = 0xAed0c38402a5d19df6E4c03F4E2DceD6e29c1ee9
AAVE = 0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2
A_SDAI = 0x4C612E3B15b96Ff9A6faED838F8d07d479a8dD4c
SWAP_ROUTER_02 = 0x68b3465833fb72A70ecDF485E0e4C7bD8665Fc45


def artifact(name):
    return "0x" + (ROOT / "out/evm" / (name + ".bin")).read_text().strip()


def compile_example(name):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "script.cob"
        subprocess.run([ROOT / "out/cobra", "compile", ROOT / "examples" / (name + ".cobra"), path], check=True)
        return path.read_bytes()


def call_bytes(rpc, tx, state):
    data = bytes.fromhex(rpc("eth_call", tx, "latest", state)[2:])
    length = int.from_bytes(data[32:64], "big")
    assert data[:32] == word(32) and len(data) == 64 + length + (-length % 32)
    return data[64:64+length]


def drawdown(rpc, state):
    # Supply historical observations in a private simulation. Each batch
    # starts from the same chain state with no recorded high.
    request = script_requests(rpc)

    # Follow the RPC guide. Only the EVM compiler builds these three images.
    def compile_on_chain(source):
        return call_bytes(rpc, request("compile", source), state)

    image = compile_on_chain((ROOT / "examples/eth_drawdown.cobra").read_bytes())
    seed = compile_on_chain(b"state.eth_high = msg.args[0]")
    read = compile_on_chain(b"state.eth_high")
    price = 153303000000
    for high, loss in [(0, 0), (2000*10**8, 2335), (1500*10**8, 0)]:
        calls = [
            request("commit", seed, [high]),
            request("preview", image), request("preview", read),
            request("commit", image), request("preview", read),
        ]
        block = {"stateOverrides": state, "calls": calls}
        rows = rpc("eth_simulateV1", {"blockStateCalls": [block], "validation": False}, "latest")[0]["calls"]
        assert [int(row["status"], 16) for row in rows] == [1]*5, rows
        for row, expected in zip(rows[1:], [loss, high, loss, max(high, price)]):
            assert row["returnData"] == "0x" + (word(1) + word(expected)).hex(), row
    print("ETH/USD drawdown previews, commits and recorded highs agree")


def inspect(rpc, state, timestamp):
    request = script_requests(rpc)

    def evaluate(name, args):
        source = (ROOT / "examples" / (name + ".cobra")).read_bytes()
        result = call_bytes(rpc, request("evalRepr", source, args), state)
        replay = call_bytes(rpc, request("executeRepr", compile_example(name), args), state)
        assert result == replay, name
        return ast.literal_eval(result.decode())

    vault_quote = evaluate("vault_to_weth", None)
    assert vault_quote == "32.496511905696160367", vault_quote
    print("sDAI to WETH via DAI", vault_quote)
    direct = 0xb4e16d0168e52d35cacd2c6185b44281ec28c9dc
    second = 0xae461ca67b15dc8dc81ce7615e0320da1a9ab8d5
    routes = evaluate("best_route", [WETH, DAI, USDC, direct, PAIR, second, 10**17])
    assert routes == {"direct": 152655217, "two_hops": 151804880, "best": "direct", "difference": 850337}
    print("WETH to USDC routes", routes)
    quote = evaluate("pool_quote", [PAIR, DAI, WETH, 10**18, 50])
    assert quote == (651310173521890, 648053622654281, 31), quote
    print("DAI to WETH quote", quote)
    # Compare both directions with an exact rational from the pool's raw slot0.
    selector = rpc("web3_sha3", "0x"+b"slot0()".hex())[:10]
    slot = rpc("eth_call", {"to": account(V3_POOL), "data": selector}, "latest")
    root = int(slot[2:66], 16)
    assert root == 2024965596030800641240470686871544
    for token, out, amount, n, d in [(USDC, WETH, 10**6, root, 2**96), (WETH, USDC, 10**18, 2**96, root)]:
        value = evaluate("v3_spot", [V3_POOL, token, amount])
        low, rem = divmod(amount * n**2, d**2)
        assert value == (out, low, low + bool(rem), 202984, 500), value
        print("V3 spot range", account(out), value[1:3])
    for via, out, price, unit in [(0, DAI, 99997252, 10**18), (DAI, USDC, 99975335, 10**6)]:
        # Independent cross-rate in output units for 0.1 WETH, then 150 bps.
        raw = -(-(153303000000 * unit) // (10 * price))
        floor = -(-(raw * 9850) // 10000)
        args = [int(SENDER, 16), WETH, via, out, 10**17, 152*unit, 140*unit, timestamp+300]
        assert evaluate("oracle_policy", args) == floor
        print("Oracle floor", account(out), floor)
    for holder in [PAIR, A_SDAI]:
        report = evaluate("defi_portfolio", [holder, DAI, VAULT, FEED, AAVE, 86400])
        print("Portfolio", account(holder), report)
        assert report["price_updated"] == 1798076699 and report["health_factor"] == "no debt"
        if holder == PAIR:
            assert report["wallet_and_vault_value"] == "3041235.97332959"
        else:
            assert report["vault"] == report["redeemable"] == "50723.694102204356732939"


def simulate(rpc, state, timestamp):
    def words(*args):
        return "".join(word(x).hex() for x in args)

    def selector(sig):
        return rpc("web3_sha3", "0x"+sig.encode().hex())[:10]

    def tx(to, data, value=0):
        return {"to": account(to), "from": SENDER, "gas": "0x600000", "data": data, "value": hex(value)}

    def balance(token):
        return tx(token, selector("balanceOf(address)") + words(owner))

    def swap(via, output, minimum, deadline, amount, policy):
        head = words(224, WETH, via, output, amount, minimum, deadline, len(policy))
        data = selector("swap(bytes,address,address,address,uint256,uint256,uint256)")
        return tx(trader, data + head + (policy + bytes(-len(policy) % 32)).hex())

    owner = int(SENDER, 16)
    runtime = int(ACCOUNT, 16)
    trader = 0x7007
    basic = compile_example("trade_policy")
    oracle = compile_example("oracle_policy")
    amount = 10**17
    # Trace the constructor separately, then provide its three initial
    # fields to eth_simulateV1, which takes calls with a destination.
    create = {"from": SENDER, "data": artifact("CobraTrader") + words(runtime, FACTORY)}
    init = rpc("debug_traceCall", create, "latest", {"tracer": "callTracer", "stateOverrides": state})
    assert init["output"] == artifact("CobraTrader.runtime")
    state[account(trader)] = {"code": init["output"], "state": {
        "0x"+words(i): "0x"+words(value) for i, value in enumerate([owner, runtime, FACTORY])}}
    before = [int(rpc("eth_call", balance(t), "latest"), 16) for t in (WETH, DAI, USDC)]
    direct = swap(0, DAI, 140*10**18, timestamp+300, amount, basic)
    calls = [
        tx(WETH, selector("deposit()"), 2*amount),
        tx(WETH, selector("approve(address,uint256)") + words(trader, 2*amount)),
        {**direct, "from": account(0x9999)},
        swap(0, DAI, 140*10**18, timestamp-1, amount, basic),
        direct, balance(DAI),
        swap(DAI, USDC, 140*10**6, timestamp+300, amount, basic), balance(USDC), balance(WETH),
    ]

    def run(batch):
        block = {"stateOverrides": state, "calls": batch}
        return rpc("eth_simulateV1", {"blockStateCalls": [block], "validation": False}, "latest")[0]["calls"]

    rows = run(calls)
    assert [int(r["status"], 16) for r in rows] == [1, 1, 0, 0, 1, 1, 1, 1, 1], rows
    assert b"unauthorized" in bytes.fromhex(rows[2]["returnData"][2:])
    assert b"deadline" in bytes.fromhex(rows[3]["returnData"][2:])
    for i, initial, symbol in [(4, before[1], "DAI"), (6, before[2], "USDC")]:
        delta = int(rows[i+1]["returnData"], 16) - initial
        assert delta == int(rows[i]["returnData"], 16) > 0
        print(f"Simulated 0.1 WETH to {symbol}, received {delta} base units, gas {int(rows[i]['gasUsed'], 16):,}")
    assert int(rows[-1]["returnData"], 16) == before[0]

    # Repeat from the same state. A much larger trade passes the low
    # owner floor but the policy rejects the price before taking input.
    large = 100*10**18
    state[SENDER]["balance"] = hex(large + 10**19)
    funded = [
        tx(WETH, selector("deposit()"), large),
        tx(WETH, selector("approve(address,uint256)") + words(trader, large)),
    ]
    control = run(funded + [swap(0, DAI, 140000*10**18, timestamp+300, large, basic)])
    assert all(int(r["status"], 16) for r in control)
    received = int(control[-1]["returnData"], 16)
    assert received >= 140000*10**18
    checked = run(funded + [swap(0, DAI, 140000*10**18, timestamp+300, large, oracle)])
    assert [int(r["status"], 16) for r in checked] == [1, 1, 0], checked
    assert b"policy minimum" in bytes.fromhex(checked[2]["returnData"][2:])
    print("100 WETH control received", received, "raw DAI. Oracle policy vetoed the same order.")
    checked = run(calls[:2] + [
        swap(0, DAI, 140*10**18, timestamp+300, amount, oracle),
        swap(DAI, USDC, 140*10**6, timestamp+300, amount, oracle),
    ])
    assert all(int(r["status"], 16) for r in checked)
    for i, j in [(2, 4), (3, 6)]:
        assert checked[i]["returnData"] == rows[j]["returnData"]
        print("With independent price floor, gas", format(int(checked[i]["gasUsed"], 16), ","))


def simulate_v3(rpc, state, timestamp):
    def words(*values):
        return b"".join(word(value) for value in values)

    def selector(signature):
        return bytes.fromhex(rpc("web3_sha3", "0x" + signature.encode().hex())[2:10])

    def tx(to, data, value=0):
        return {"to": account(to), "from": SENDER, "gas": "0x600000",
                "data": "0x" + data.hex(), "value": hex(value)}

    image = compile_example("v3_multihop_trade")
    create = {"from": SENDER, "data": artifact("CobraExecutor")}
    init = rpc("debug_traceCall", create, "latest", {"tracer": "callTracer", "stateOverrides": state})
    # The owner and deployment address are immutable constructor data.
    executor = int(init["to"], 16)
    assert init["output"].startswith(artifact("CobraExecutor.runtime"))
    state[account(executor)] = {"code": init["output"], "state": {}}

    amount = 10**17
    minimum = 140 * 10**18
    args = [SWAP_ROUTER_02, WETH, USDC, DAI, 500, 100, int(SENDER, 16),
            amount, minimum, timestamp + 300]
    image_payload = word(len(image)) + image + bytes(-len(image) % 32)

    def execute_data(floor):
        values = args.copy()
        values[8] = floor
        return (selector("execute(bytes,int256[])") + words(64, 64 + len(image_payload))
                + image_payload + word(len(values)) + words(*values))

    def token_call(token, method, *params):
        return tx(token, selector(method) + words(*params))

    before = int(rpc("eth_call", token_call(DAI, "balanceOf(address)", int(SENDER, 16)), "latest"), 16)
    calls = [
        tx(WETH, selector("deposit()"), amount),
        token_call(WETH, "transfer(address,uint256)", executor, amount),
        tx(executor, execute_data(minimum)),
        token_call(DAI, "balanceOf(address)", int(SENDER, 16)),
        token_call(WETH, "balanceOf(address)", executor),
        token_call(WETH, "allowance(address,address)", executor, SWAP_ROUTER_02),
    ]
    rows = rpc("eth_simulateV1", {"blockStateCalls": [{"stateOverrides": state,
        "calls": calls}], "validation": False}, "latest")[0]["calls"]
    assert all(int(row["status"], 16) for row in rows), rows
    returned = bytes.fromhex(rows[2]["returnData"][2:])
    assert returned[:32] == word(32)
    received = int(returned[64:64 + int.from_bytes(returned[32:64], "big")])
    assert received >= minimum
    assert int(rows[3]["returnData"], 16) - before == received
    assert int(rows[4]["returnData"], 16) == 0
    assert int(rows[5]["returnData"], 16) == 0
    print("Simulated V3 WETH -> USDC -> DAI via CobraExecutor, received", received,
          "DAI base units; gas", int(rows[2]["gasUsed"], 16))

    rejected = calls[:2] + [
        tx(executor, execute_data(1000 * 10**18)),
        token_call(WETH, "balanceOf(address)", executor),
        token_call(WETH, "allowance(address,address)", executor, SWAP_ROUTER_02),
        token_call(DAI, "balanceOf(address)", int(SENDER, 16)),
    ]
    failed = rpc("eth_simulateV1", {"blockStateCalls": [{"stateOverrides": state,
        "calls": rejected}], "validation": False}, "latest")[0]["calls"]
    assert [int(row["status"], 16) for row in failed] == [1, 1, 0, 1, 1, 1]
    assert int(failed[3]["returnData"], 16) == amount
    assert int(failed[4]["returnData"], 16) == 0
    assert int(failed[5]["returnData"], 16) == before
    print("A V3 minimum-output failure preserves executor funds and zero allowance")


def main():
    if not os.getenv("FORK_RPC_URL"):
        raise SystemExit("Set FORK_RPC_URL to an Ethereum archive RPC endpoint.")
    with local_evm(os.environ["FORK_RPC_URL"], BLOCK) as rpc:
        block = rpc("eth_getBlockByNumber", "latest", False)
        assert block["hash"] == HASH, block["hash"]
        print("Local Ethereum fork at", BLOCK)
        state = {
            SENDER: {"balance": hex(10**19), "nonce": "0x0"},
            COMPILER: {"code": artifact("CobraCompiler.runtime")},
            ACCOUNT: {"code": artifact("Cobra.runtime"), "state": {
                "0x"+word(0).hex(): "0x"+word(int(COMPILER, 16)).hex()}},
        }
        timestamp = int(block["timestamp"], 16)
        inspect(rpc, state, timestamp)
        drawdown(rpc, state)
        simulate(rpc, state, timestamp)
        simulate_v3(rpc, state, timestamp)


if __name__ == "__main__":
    main()
