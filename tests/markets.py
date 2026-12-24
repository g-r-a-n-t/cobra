"""Fixed, independent ABI replies and integer reference calculations."""
from math import isqrt
from random import Random

from differential import ROOT, invoke
from evm_host import account, responder


def arithmetic(check, fault):
    rng = Random(443)
    count = 0

    def verify(expr, result):
        nonlocal count
        check(expr, result)
        assert invoke("-c", expr).stdout == f"{result}\n"
        count += 1

    for n in [0, 1, 2, 3, 4, 5, 10**18 + 1, 2**255 - 1]:
        verify(f"sqrt({n})", isqrt(n))
    for _ in range(12):
        x = rng.randrange(1, 2**190)
        rate = rng.randrange(10001)
        verify(f"min_out({x},{rate})", (x * (10000-rate) + 9999) // 10000)
        verify(f"max_in({x},{rate})", x * (10000+rate) // 10000)
        verify(f"clamp({x},0,1000)", min(x, 1000))
        y = rng.randrange(2*x)
        verify(f"price_impact({x},{y})", (max(0, x-y)*10000 + x-1) // x)
        for label, unit in (("wad", 10**18), ("ray", 10**27)):
            a = rng.randrange(1, 3*unit)
            verify(f"{label}_mul({x},{a})", x*a//unit)
            verify(f"{label}_div({x},{a})", x*unit//a)
        decimals = rng.randrange(77)
        verify(f"scale({x},{decimals},0)", x//10**decimals)
        verify(f"scale_up({x},{decimals},0)", (x+10**decimals-1)//10**decimals)
        amount, a = [rng.randrange(1, 2**111) for _ in range(2)]
        b = rng.randrange(1, 2**112)
        verify(f"uniswap_v2.quote({amount},{a},{b})", amount*997*b//(1000*a+997*amount))
    for expr, code in [
        ("scale(6,0,76)", 5), ("scale(1,77,0)", 19), ("scale_up(-1,1,0)", 19),
        ("wad_div(2,0)", 6), ("price_impact(0,1)", 6), ("max_in(2**254,10000)", 5),
        ("min_out(4,10001)", 19), ("clamp(1,3,2)", 19), ("sqrt(True)", 15),
        ("uniswap_v2.quote(1,0,1)", 19), ("uniswap_v2.quote(2**112,1,1)", 19),
        ("uniswap_v2.quote(1,2**112-1,42)", 19), ("uniswap_v2.try_quote(1,2,3)", 3),
    ]:
        fault("eval", expr.encode(), code, 0)
    print(f"{count} financial arithmetic cases agree with Python on native and EVM")


def markets(rpc, override, check, fault, now):
    owner, token, vault, feed, pool, pair, adapter = range(0x7001, 0x7008)
    override[account(token)] = responder(rpc, {"balanceOf(address)": 2500000, "decimals()": 6})
    vault_api = {
        "asset()": token, "totalAssets()": 10**9, "balanceOf(address)": 1000,
        "maxDeposit(address)": 2**256-1, "maxMint(address)": 2**256-1,
        "maxWithdraw(address)": 2999999, "maxRedeem(address)": 600,
        "convertToAssets(uint256)": 5_000_000, "convertToShares(uint256)": 1000,
        "previewRedeem(uint256)": 2999999, "previewWithdraw(uint256)": 610,
        "previewDeposit(uint256)": 599, "previewMint(uint256)": 3000001,
    }
    override[account(vault)] = responder(rpc, vault_api)
    override[account(feed)] = responder(rpc, {
        "latestRoundData()": (1, 125000000, now-100, now-60, 1), "decimals()": 8,
    })
    override[account(pool)] = responder(rpc, {
        "getUserAccountData(address)": (100, 25, 50, 8000, 7000, 3200000000000000000),
    })
    override[account(pair)] = responder(rpc, {
        "token0()": token, "token1()": vault, "getReserves()": (10000, 20000, 80),
        "slot0()": (2**96, -7, 0, 1, 4, 0, 1), "liquidity()": 2**128-1, "fee()": 3000,
    })
    override[account(adapter)] = {"code": "0x" + (ROOT / "out/evm/CobraVaultAdapter.runtime.bin").read_text().strip()}
    for name, arg, expected in [
        ("asset", "", token), ("total_assets", "", 10**9),
        ("max_deposit", ",1", -1), ("max_mint", ",1", -1),
        ("max_withdraw", ",1", 2999999), ("max_redeem", ",1", 600),
        ("convert_to_assets", ",1000", 5000000), ("convert_to_shares", ",5000000", 1000),
        ("preview_redeem", ",600", 2999999), ("preview_withdraw", ",3000000", 610),
        ("preview_deposit", ",3000000", 599), ("preview_mint", ",600", 3000001),
    ]:
        check(f"erc4626.{name}({vault}{arg})", expected)
    check(f"adapter.snapshot({adapter},{vault},{owner})", (1000, 5000000, 600, 2999999))
    check(f"uniswap_v3.slot0({pair})", (2**96, -7))
    check(f"uniswap_v3.liquidity({pair})", 2**128-1)
    check(f"uniswap_v3.fee({pair})", 3000)
    check(f"chainlink.try_latest({feed})", (True, (125000000, now-60)))
    check(f"erc4626.try_max_redeem({feed},1)", (False, 0))
    report = (ROOT / "examples/defi_portfolio.cobra").read_text()
    args = [owner, token, vault, feed, pool, 60]
    expected = {"wallet": "2.500000", "vault": "5.000000", "redeemable": "2.999999",
                "wallet_and_vault_value": "9.37500000", "price_updated": now-60,
                "aave_collateral_base": 100, "aave_debt_base": 25,
                "health_factor": "3.200000000000000000"}
    image = check(report, expected, args)
    fault("evalRepr", report.encode(), 11, report.index("assert block.timestamp"), args[:-1]+[59])
    trade = (ROOT / "examples/pool_quote.cobra").read_text()
    trade_args = [pair, token, vault, 100, 50]
    trade_image = check(trade, (197, 197, 150), trade_args)
    check(trade, (49, 49, 200), [pair, vault, token, 100, 50])
    spot = (ROOT / "examples/v3_spot.cobra").read_text()
    check(spot, (vault, 500, 500, -7, 3000), [pair, token, 500])
    # An exact square here needs 320 bits. Test the bounds in both directions.
    extreme = 0x7011
    root = 2**160 - 1
    override[account(extreme)] = responder(rpc, {
        "token0()": token, "token1()": vault, "slot0()": (root, 887272, 0, 1, 4, 0, 1),
        "liquidity()": 1, "fee()": 500,
    })
    check(spot, (vault, 2**128 - 1, 2**128, 887272, 500), [extreme, token, 1])
    check(spot, (token, 0, 1, 887272, 500), [extreme, vault, 1])
    target = 0x7010
    for signature, reply, method in [
        ("getReserves()", (2**112, 0, 0), "uniswap_v2.reserves"),
        ("getReserves()", (1, 1, 2**32), "uniswap_v2.reserves"),
        ("slot0()", (1, 2**23, 0, 0, 0, 0, 1), "uniswap_v3.slot0"),
        ("slot0()", (1, -1, 0, 0, 0, 0, 2), "uniswap_v3.slot0"),
        ("liquidity()", 2**128, "uniswap_v3.liquidity"),
        ("fee()", 2**24, "uniswap_v3.fee"),
        ("asset()", 2**160, "erc4626.asset"),
        ("latestRoundData()", (2**80, 1, 0, 1, 0), "chainlink.latest"),
        ("latestRoundData()", (1, 2, 3, 4), "chainlink.latest"),
        ("latestRoundData()", (1, 2, 3, 4, 5, 6), "chainlink.latest"),
    ]:
        override[account(target)] = responder(rpc, {signature: reply})
        fault("eval", f"{method}({target})".encode(), 22, 0)
        check(f"{method.replace('.', '.try_')}({target})", (False, 0))
    override[account(target)] = responder(rpc, {
        "latestRoundData()": (1, -1, 0, 7, 1),
        "getUserAccountData(address)": (0, 0, 0, 0, 0, 2**256-1),
    })
    check(f"chainlink.latest({target})", (-1, 7))
    check(f"aave.account({target},1)", (0, 0, 0, 0, 0, -1))
    for price, updated in ((-1, now), (1, now+1), (1, 0)):
        override[account(target)] = responder(rpc, {"latestRoundData()": (1, price, 0, updated, 1)})
        fault("evalRepr", report.encode(), 11, report.index("assert price"), [owner, token, vault, target, pool, 60])
    print("Vault, feed, pool, adapter and lending reads agree, including narrow fields and failed calls")
    return [("DeFi portfolio", report, image, args), ("V2 quote", trade, trade_image, trade_args)]
