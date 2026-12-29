[Cobra](../README.md) / [Documentation](README.md)

# Example scripts

Each example is a standalone script. Run calculations with `./out/cobra examples/NAME.cobra` after `make native`. Use the [browser playground](playground.md#read-ethereum-now) for live reads and [call previews](#preview-an-unsigned-call). Saved fields and external actions need [your own deployment](modes.md#owned-interpreter). Addresses such as `0x1001` belong to local test fixtures. Replace them when using a real network.

[Account](#inspect-an-account) · [ABI reads](#inspect-token-metadata-bytes) · [Call plan](#preview-an-unsigned-call) · [Markets](#compare-live-pools) · [Saved fields](#save-fields) · [Calculations](#which-swap-route-wins-after-gas)

## Run offline

| Script | What to try |
| --- | --- |
| [Average readings](../examples/average.cobra) | Run with `-- 12 19 16` to return 15 |
| [Minimum output](../examples/minimum.cobra) | Run with `-- 2000 50` for a 50 bp tolerance |
| [Compare routes after gas](../examples/compare_routes.cobra) | Find the gas price where the better route changes |
| [Net quotes](../examples/net_quotes.cobra) | Rank venues after their percentage fees |
| [Fee breakdown](../examples/fees.cobra) | Format fee and net amounts as exact decimal strings |
| [Split a payment](../examples/split.cobra) | Distribute every base unit between recipients |
| [Rebalance band](../examples/rebalance.cobra) | Classify a price below, inside or above a band |
| [Caller check](../examples/allowance.cobra) | Test a caller and amount policy. The CLI uses the zero address |
| [Odd squares](../examples/squares.cobra) | Sum a filtered range without building a list |
| [Scores](../examples/scores.cobra) | Group, total and filter dictionary entries |
| [Factorial](../examples/factorial.cobra) | Trace a recursive call and an assertion |

## Read the EVM

### Accounts, tokens and ABI replies

| Script | What to supply |
| --- | --- |
| [Account snapshot](../examples/account_snapshot.cobra) | One address. Read its ETH, code presence and block number |
| [USDC supply now](../examples/live_usdc.cobra) | None. The browser playground reads real mainnet supply and block number |
| [Contract wallet signature](../examples/erc1271_signature.cobra) | Wallet address as one argument; replace the sample digest and signature in the file. Checks ERC-1271 at the selected block |
| [ERC-20 metadata bytes](../examples/erc20_metadata_bytes.cobra) | Token address as one argument. Reads dynamic `name()` and `symbol()` replies plus decimals |
| [Revert inspector](../examples/revert_inspector.cobra) | Target address as one argument; edit the selector. Shows returned data, an ABI error reason or a panic code |
| [Token watchlist](../examples/token_watch.cobra) | An owner followed by the token addresses to query |
| [Portfolio](../examples/portfolio.cobra) | Caller and two tokens configured in source |
| [Allowance](../examples/check_allowance.cobra) | Caller, example token and spender |
| [First funded token](../examples/first_funded.cobra) | Caller and an ordered list in source |
| [Token mask](../examples/token_mask.cobra) | Caller and a watchlist in source |

### Markets and portfolios

| Script | What to supply |
| --- | --- |
| [USDC in selected V3 pools](../examples/live_usdc_v3_pools.cobra) | None. Sums USDC balances at selected pools, not all V3 liquidity |
| [V3 pool raw read](../examples/live_pool_tick_spacing.cobra) | None. Uses `raw_staticcall` for a method outside the built-in helpers |
| [Vault to WETH](../examples/vault_to_weth.cobra) | Mainnet addresses are in the file. Change the holder to explore |
| [DeFi portfolio](../examples/defi_portfolio.cobra) | Owner, token, vault, feed, Aave pool, maximum feed age |
| [Best V2 route](../examples/best_route.cobra) | Input, intermediate and output tokens, three pairs and a raw amount |
| [Call plan preview](../examples/route_call_plan.cobra) | Router, raw input, tolerance and recipient. Local pair fixtures produce a proposed swap and its calldata |
| [V2 quote](../examples/pool_quote.cobra) | Pair, input token, output token, amount, tolerance in basis points |
| [V3 spot range](../examples/v3_spot.cobra) | Pool, input token, raw amount. Returns bounds before fees or price impact |
| [Swap check](../examples/swap_check.cobra) | Caller, example token, router, input amount and supplied quote |

### Inspect an account

The [account snapshot](../examples/account_snapshot.cobra) is the default playground example. Local address `0x1001` has sample contract code and no ETH. Changing the argument to `0xcafe` shows the local caller with 3 ETH and no code. On **Live Ethereum**, supply an address on that chain to read its state at the selected block.

### USDC held by selected V3 pools

[live_usdc_v3_pools.cobra](../examples/live_usdc_v3_pools.cobra) asks the [Ethereum V3 factory](https://developers.uniswap.org/docs/protocols/v3/deployments/v3-ethereum-deployments) for the USDC pools paired with WETH, DAI, USDT and WBTC at fee values 100, 500, 3,000 and 10,000. Those values mean 0.01%, 0.05%, 0.3% and 1%. For each pool found, it reads USDC's `balanceOf(pool)`, returns the balance in six-decimal USDC units, and sums the selected pools at one block.

The result covers ERC-20 balances at these selected pools. It excludes other V3 pools and does not measure active liquidity. V3's factory provides `getPool(tokenA, tokenB, fee)` for known pairs; discovering every USDC pool requires a separate pool index built from factory creation events. Add counterpart addresses to `pairs` to inspect more named pairs. Run the script in the playground's **Live Ethereum** mode to get a current block and result.

### Check a contract wallet signature

[erc1271_signature.cobra](../examples/erc1271_signature.cobra) calls the standard `isValidSignature(bytes32,bytes)` method through `CobraReader`. Set the wallet address in the playground's **Arguments** field, then replace the sample digest and signature hex in the source. The digest must be the exact 32-byte hash the wallet signed; Cobra does not derive it from a message. The result is `True` only when the call succeeds and returns the ERC-1271 magic value in a 32-byte ABI word. A wallet without a valid signature returns `False`. The chosen block matters because a contract wallet's authorization can change. See [ERC-1271](https://eips.ethereum.org/EIPS/eip-1271).

### Inspect token metadata bytes

[erc20_metadata_bytes.cobra](../examples/erc20_metadata_bytes.cobra) follows the ABI offset and length words returned by `name()` and `symbol()`, checks bounds, and returns their raw bytes alongside `decimals()`. Enter a token address as the sole argument. The playground preloads mainnet USDC. Cobra displays the name and symbol as escaped bytes; it does not convert a dynamic ABI string to display text. This makes the script a useful decoder example and a starting point for a future text conversion helper.

### Inspect a failed call

[revert_inspector.cobra](../examples/revert_inspector.cobra) makes one `raw_staticcall` and inspects its returned bytes. Edit `fail()` to the method you want to probe, then enter the target address. It recognizes standard `Error(string)` and `Panic(uint256)` revert payloads and otherwise returns the raw bytes. This is a read-only diagnostic script; a method that needs to change state may fail under `STATICCALL` for that reason alone.

### Preview an unsigned call

[route_call_plan.cobra](../examples/route_call_plan.cobra) compares direct and two-hop V2 routes for one exact input. It reads three local pair fixtures, chooses the larger quoted output, estimates the chosen route's loss against the reserve-ratio spot value in basis points, and applies a separate 50 basis point minimum-output tolerance. With the playground defaults, it chooses the route through DAI: the quote is 2,579.185668 sample USDC, the minimum is 2,566.289740, and the quote is 81 basis points below the no-fee spot estimate. The comparison includes swap fees and price impact; the 50 basis points are an additional limit for a later execution.

The result contains `to`, `value_wei` and `calldata` for [`swapExactTokensForTokens`](https://github.com/Uniswap/v2-periphery/blob/master/contracts/UniswapV2Router02.sol). This **read-only preview** shows the same inputs for both proposed builders.

| Mode | Who would use the result? |
| --- | --- |
| [Transaction builder](modes.md#transaction-builder) | A wallet adds transaction details and asks the user to sign. |
| [Call builder](modes.md#call-builder) | A contract checks the proposed destination and arguments before calling the router itself. |

Today the playground displays the calldata as escaped bytes. It never signs or submits the swap. The script requires local chain ID 31337 and uses a placeholder router at `0x4001`. To adapt the preview, replace the addresses and chain ID, verify that the pairs belong to the router’s factory and check the recipient and deadline. The account that ultimately calls the router needs the input tokens and the appropriate allowance. The quote can change before execution.

## Save fields

Run these examples on your own [core `Cobra` contract](contracts.md#saved-fields). In the playground each run starts with empty fields.

| Script | How it runs |
| --- | --- |
| [ETH drawdown](../examples/eth_drawdown.cobra) | Compare a recent ETH/USD reading with [your saved high](contracts.md#track-a-personal-high) |
| [Counter](../examples/counter.cobra) | Accumulate a count using [saved fields](contracts.md#saved-fields) |
| [Daily check-in](../examples/check_in.cobra) | Check the timestamp before recording a visit |

## Run authorized actions

| Script | How it runs |
| --- | --- |
| [Basic trade policy](../examples/trade_policy.cobra) | The [optional trader](defi.md#trade-policies) supplies eight arguments and enforces the returned floor |
| [Oracle trade policy](../examples/oracle_policy.cobra) | Require a floor based on two independent price feeds for the example routes |
| [Raw token transfer](../examples/raw_transfer.cobra) | An [owner-controlled executor](raw-calls.md) checks its balance and sends a standard ERC-20 through arbitrary calldata |
| [Vault migration](../examples/move_vault.cobra) | Route the proceeds of a redemption by vault capacity and check the shares received |
| [V3 multi-hop trade](../examples/v3_multihop_trade.cobra) | An owner-controlled executor builds a two-pool path, approves its input, checks received output and clears approval |

### Execute a V3 route through CobraExecutor

[v3_multihop_trade.cobra](../examples/v3_multihop_trade.cobra) targets the four-field `exactInput((bytes,address,uint256,uint256))` interface used by [Uniswap's V3 swap router interface](https://github.com/Uniswap/swap-router-contracts/blob/main/contracts/interfaces/IV3SwapRouter.sol). Its ten integer arguments are router, input token, intermediate token, output token, first fee, second fee, recipient, input amount, minimum output and deadline. The executor must already hold the input tokens. The script checks the deadline, balance and zero starting allowance; approves exactly the input amount; builds the packed path; calls the router; compares the recipient's output balance; then clears the allowance. A failure reverts the entire executor transaction.

Run this example through your own `CobraExecutor`. The playground reader rejects `raw_call`. The script checks the deadline because this four-field router method has no deadline argument. Test the chosen router, tokens, path, amount and recipient on a fork before a funded execution. The older five-field `exactInput` interface has a different selector and layout.

## Compare live pools

A direct swap from WETH to USDC and a route through DAI both produce USDC. That makes their raw outputs comparable. [best_route.cobra](../examples/best_route.cobra) first figures out which reserve belongs to the input token. Each hop uses the previous hop's output.

```python
# Compare direct and two-hop quotes for the same raw input.
def quote(pair, sell, buy, amount):
    a, b = uniswap_v2.token0(pair), uniswap_v2.token1(pair)
    x, y, _ = uniswap_v2.reserves(pair)
    if (sell, buy) == (b, a):
        return uniswap_v2.quote(amount, y, x)
    assert (sell, buy) == (a, b)
    return uniswap_v2.quote(amount, x, y)

sell, via, buy, direct, first, second, amount = msg.args
assert sell != via and via != buy and sell != buy
one = quote(direct, sell, buy, amount)
middle = quote(first, sell, via, amount)
two = quote(second, via, buy, middle) if middle else 0
{
    'direct': one,
    'two_hops': two,
    'best': 'direct' if one >= two else 'two hops',
    'difference': abs(one - two),
}
```

With an Ethereum archive endpoint in `FORK_RPC_URL`, compare **0.1 WETH** at the same block for all three pairs. The first three arguments are WETH, DAI and USDC. Next come the WETH/USDC, WETH/DAI and DAI/USDC pairs, then the raw input.

```sh
make evm
python3 -B read.py --block 26697252 examples/best_route.cobra \
  0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2 \
  0x6b175474e89094c44da98b954eedeac495271d0f \
  0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48 \
  0xb4e16d0168e52d35cacd2c6185b44281ec28c9dc \
  0xa478c2975ab1ea89e8196811f51a7b7ade33eb11 \
  0xae461ca67b15dc8dc81ce7615e0320da1a9ab8d5 \
  100000000000000000
```

```text
{'direct': 152655217, 'two_hops': 151804880, 'best': 'direct', 'difference': 850337}
```

The direct route quotes **152.655217 USDC**, ahead by 0.850337 USDC before gas. Both routes use the same initial reserves. The [trade simulation](defi.md#fork-measurements) executes two orders in sequence, so the first order changes the reserves for the second.

This example assumes standard 30 bp Uniswap V2 pairs. It compares outputs and makes no trade. Include the gas cost in the output currency before treating the larger quote as the better net result.

## Read a DeFi position

[The portfolio script](../examples/defi_portfolio.cobra) reports a wallet's DAI, the underlying value of its sDAI, how much it could redeem and its Aave account data. It checks the vault asset and the age of the price feed. It keeps Aave's base units separate from the dollar estimate.

With Python 3, Anvil and `FORK_RPC_URL` set to an Ethereum archive endpoint, run the script at a fixed block. The six arguments are the account, token, vault, price feed, lending pool and maximum feed age in seconds.

```sh
make evm
python3 -B read.py --block 26697252 examples/defi_portfolio.cobra \
  0x4c612e3b15b96ff9a6faed838f8d07d479a8dd4c \
  0x6b175474e89094c44da98b954eedeac495271d0f \
  0x83f20f44975d03b1b09e64809b757c47f942beea \
  0xaed0c38402a5d19df6e4c03f4e2dced6e29c1ee9 \
  0x87870bca3f3fd6335c3f4ce8392d69350b4fa4e2 86400
```

At this block the example account holds shares worth **50,723.694102204356732939 DAI**. The redemption preview matches that amount. Try changing `86400` to `1` to see the freshness check fail on line 7.

[read.py](../read.py) runs the EVM contracts on a local fork using `eth_call`. It needs no wallet or key. Omit `--block` for the fork tip. See the [DeFi guide](defi.md) for pool quotes, vault limits, price checks, adapters and simulated trades.

## Which swap route wins after gas?

Two routes sell the same amount of a token for ETH. A second hop gets you an extra 0.0006 ETH but uses 80,000 more gas. [Compare the quotes](../examples/compare_routes.cobra) at three gas prices.

```python
def best_route(gas_price):
    direct = 0.5000 ether - 110_000 * gas_price
    two_hops = 0.5006 ether - 190_000 * gas_price
    return 'two hops' if two_hops > direct else 'direct'

[best_route(p) for p in [5 gwei, 7.5 gwei, 10 gwei]]
# => ['two hops', 'direct', 'direct']
```

The result is `['two hops', 'direct', 'direct']`. At 5 gwei the extra hop costs 0.0004 ETH, so you keep 0.0002 ETH more. At 7.5 gwei the routes tie and the script picks the direct route. At 10 gwei the direct route wins outright.

The quotes and swap gas figures are sample inputs. Cobra does the arithmetic in integer wei. For real quotes, [read pool reserves](../examples/pool_quote.cobra) or [check a wallet and vault against a price feed](../examples/defi_portfolio.cobra). The interpreter has no spending authority. An optional [owner-controlled trader](defi.md#trade-policies) can use a script to decide whether to execute a swap.

## Find the first token with a full unit available

[Check a list of ERC-20s](../examples/first_funded.cobra) in order of preference. Stop as soon as the caller has at least one whole token.

```python
tokens = [0x1003, 0x1002, 0x1001]
for token in tokens:
    if not token.has_code:
        continue
    if erc20.balance_of(token, msg.sender) >= units('1', erc20.decimals(token)):
        break
else:
    token = 0
token
```

In the local EVM example, `continue` skips `0x1003` because it has no code. The caller holds 0.35 of `0x1002` and 25.50 of `0x1001`, so `break` leaves `token` set to `0x1001`. If the loop finishes without a match, `else` sets the result to zero. Use known token addresses. A contract with code can still fail a token read, which stops the script.

For a single known token, `erc20.balance_of(token, msg.sender) if token.has_code else 0` skips the balance call when the address has no code. The same precompiled script will query the balance once the token is deployed.

## Check several token balances in one call

[Return a bit mask](../examples/token_mask.cobra) with one bit per address in a watchlist. Each set bit means the caller holds a nonzero balance of that token.

```python
tokens = [0x1001, 0x1003, 0x1002]
funded = 0
for i, token in enumerate(tokens):
    if token.has_code and erc20.balance_of(token, msg.sender) > 0:
        funded |= 1 << i
funded
```

In the local example the first and third tokens have balances. The middle address has no code, so the script skips that call. The result is `5` (binary `0b101`). Test position `i` with `funded & (1 << i) != 0`. This mask can hold 255 positions, numbered 0 through 254, in a positive signed integer. A token read that fails stops the script.

## Compare two quotes after fees

[Compare two offers for the same trade](../examples/net_quotes.cobra). Each row gives the venue, the gross ETH output and a fee in basis points. The function returns both the amount you keep and the fee.

```python
def after_fee(gross, rate):
    fee = bps(gross, rate)
    return gross - fee, fee

quotes = [('A', 0.5 ether, 30), ('B', 0.4995 ether, 5)]
best, net, fee = '', 0, 0
for venue, gross, rate in quotes:
    candidate, charge = after_fee(gross, rate)
    if candidate > net:
        best, net, fee = venue, candidate, charge

best, format_units(net, 18), format_units(fee, 18)
# => ('B', '0.499250250000000000', '0.000249750000000000')
```

Venue A offers more ETH up front but leaves only 0.4985 ETH after fees. Venue B wins. The result is `('B', '0.499250250000000000', '0.000249750000000000')`. The script uses sample quotes, excludes gas and places no orders.

## Split a payment down to the last unit

Suppose a token has six decimal places. If you [split 100 tokens three ways](../examples/split.cobra), paying everyone 33.333333 would leave one unit behind.

```python
total = units("100", 6)
people = 3
share = total // people
extra = total % people
payouts = [share + (i < extra) for i in range(people)]
assert sum(payouts) == total
[format_units(p, 6) for p in payouts]
# => ['33.333334', '33.333333', '33.333333']
```

The result is `['33.333334', '33.333333', '33.333333']`. The first `extra` recipients each get one additional unit because `True` adds 1 and `False` adds 0. Try `./out/cobra examples/split.cobra` locally.
