[Cobra](../README.md) / [Documentation](README.md)

# DeFi scripts in Cobra

Start with [a portfolio](../examples/defi_portfolio.cobra), [a pool quote](../examples/pool_quote.cobra) or [a trade policy](../examples/oracle_policy.cobra). Each script fits in one file. The same bytecode runs against different accounts or amounts through `msg.args`.

[Compare the five modes](modes.md#one-swap-in-five-modes) for a swap. The core `Cobra` contract reads protocols through built-in methods. The playground’s `CobraReader` can also make arbitrary static calls and [preview router calldata](examples.md#preview-an-unsigned-call). To execute a trade today, the optional [trader](#trade-policies) runs V2 swaps and an [owned executor](raw-calls.md) can send zero-value calls from its own address. **All contracts are experimental and unaudited. Use a local fork for experiments.**

## Quote a trade on a local fork

Set `FORK_RPC_URL` to an Ethereum archive endpoint. With Fe, Python 3 and Anvil installed, this command reads the DAI/WETH pair, verifies the token order and quotes 1 DAI with a 50 basis point tolerance.

```sh
make evm
python3 -B read.py --block 26697252 examples/pool_quote.cobra \
  0xa478c2975ab1ea89e8196811f51a7b7ade33eb11 \
  0x6b175474e89094c44da98b954eedeac495271d0f \
  0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2 \
  1000000000000000000 50
```

The result is `(651310173521890, 648053622654281, 31)`. The first two numbers are the quote and minimum output in WETH base units. The third is the shortfall in basis points against the pre-trade reserve ratio, including the pool fee. A spot quote can change or be manipulated. Set an independent price bound before trading.

[read.py](../read.py) starts Anvil on loopback, loads [`Cobra` and `CobraCompiler`](contracts.md) through local state overrides and calls `evalReprWithArgs`. Only the fork needs remote state. The provider can see its state queries. Use `--sender 0x…` to change the simulated caller from zero, and omit `--block` to use the current tip. The helper prints the chain and block on stderr and the script result on stdout. It never signs or submits transactions.

Try [comparing two routes](examples.md#compare-live-pools) with the same input and block.

## Read protocol data

Pass the target contract first. Addresses are unsigned 160-bit integers. Amounts are raw token or share units. Know which chain, market and feed each address represents. ABI validation cannot establish that a contract tells the truth.

### Vaults

Use [ERC-4626](https://eips.ethereum.org/EIPS/eip-4626) conversions for accounting and previews for an operation of a particular size. A preview alone does not check the holder's limit. The [portfolio](examples.md#read-a-defi-position) keeps the book value and likely exit proceeds separate.

```python
vault, owner = msg.args
shares = erc20.balance_of(vault, owner)
assets = erc4626.convert_to_assets(vault, shares)
liquid = min(shares, erc4626.max_redeem(vault, owner))
redeemable = erc4626.preview_redeem(vault, liquid) if liquid else 0
assets, redeemable
```

| Call | Result |
| --- | --- |
| `erc4626.asset(vault)`, `erc4626.total_assets(vault)` | Underlying token address and total assets managed, respectively |
| `erc4626.convert_to_shares(vault, assets)`, `erc4626.convert_to_assets(vault, shares)` | Estimated shares or underlying assets |
| `erc4626.max_deposit(vault, receiver)`, `erc4626.max_mint(vault, receiver)` | Deposit limit in assets or mint limit in shares. An unlimited `uint256.max` becomes `-1` |
| `erc4626.max_withdraw(vault, owner)`, `erc4626.max_redeem(vault, owner)` | Exit limit in assets or shares |
| `erc4626.preview_deposit(vault, assets)`, `erc4626.preview_mint(vault, shares)` | Shares received or assets required |
| `erc4626.preview_withdraw(vault, assets)`, `erc4626.preview_redeem(vault, shares)` | Shares required or assets received |

### Prices and lending

`chainlink.latest(feed)` extracts the signed answer and `updatedAt` from [Chainlink's five-word reply](https://docs.chain.link/data-feeds/api-reference). `chainlink.decimals(feed)` gives the answer's decimal scale. Each script decides how old an answer can be and whether negative values make sense. For a positive price, check all three conditions before calculating with it.

```python
feed, max_age = msg.args
price, updated = chainlink.latest(feed)
assert price > 0 and 0 < updated <= block.timestamp
assert block.timestamp - updated <= max_age
format_units(price, chainlink.decimals(feed))
```

`aave.account(pool, owner)` returns all six [Aave V3 account fields](https://github.com/aave/aave-v3-core/blob/master/contracts/interfaces/IPool.sol) in order.

```python
pool, owner = msg.args
collateral, debt, available, threshold, ltv, health = aave.account(pool, owner)
if debt:
    assert health >= 12 * 10**17  # example threshold of 1.2
collateral, debt, available
```

Collateral, debt and available borrowing capacity use the pool's base currency and scale. Check the market configuration before comparing them with a feed. The liquidation threshold and loan-to-value ratio use basis points. The health factor uses 18 decimals. When debt is zero and [the pool returns the unsigned maximum](https://github.com/aave/aave-v3-core/blob/master/contracts/protocol/libraries/logic/GenericLogic.sol), Cobra returns `-1`. Branch on debt before comparing health factors.

### Pools

| Call | Result |
| --- | --- |
| `uniswap_v2.token0(pair)`, `uniswap_v2.token1(pair)` | Token addresses in reserve order |
| `uniswap_v2.reserves(pair)` | `(reserve0, reserve1, timestamp)` with the pair's 32-bit timestamp |
| `uniswap_v2.quote(amount_in, reserve_in, reserve_out)` | Exact-input quote using the [standard 30 bp formula](https://github.com/Uniswap/v2-periphery/blob/master/contracts/libraries/UniswapV2Library.sol), rounded down |
| `uniswap_v3.token0(pool)`, `uniswap_v3.token1(pool)` | Token addresses in pool order |
| `uniswap_v3.slot0(pool)` | `(sqrtPriceX96, tick)` with a signed tick |
| `uniswap_v3.liquidity(pool)`, `uniswap_v3.fee(pool)` | Active liquidity and pool fee in millionths, respectively |

The V2 quote is pure arithmetic and works offline. It requires a positive amount and reserves, with each reserve and the new input reserve fitting in 112 bits. A tiny trade can round to zero. V3 support currently covers [pool state](https://github.com/Uniswap/v3-core/blob/main/contracts/interfaces/pool/IUniswapV3PoolState.sol). A V3 swap may cross ticks, so the V2 formula does not apply.

[v3_spot.cobra](../examples/v3_spot.cobra) bounds the spot value of a raw input amount. It preserves both rounding directions when the square of the 160-bit price would overflow. At the pinned block, the USDC/WETH pool at `0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640` values 1 WETH between **1,530.819090 and 1,530.819091 USDC** before fees and price impact. The fork test compares both directions with the exact fraction computed from the raw pool response.

### Adapters

`adapter.snapshot(adapter, market, owner)` calls `cobraSnapshot(address,address)` and returns four unsigned values that fit in Cobra integers. An external adapter defines their meaning. This lets a new protocol expose a fixed view without adding its selector and decoder to the core interpreter.

The optional [CobraVaultAdapter](../ingots/cobra_defi/src/vault.fe) returns `(shares, assets, liquid_shares, proceeds)` using the same calculation as the vault example. Build it with `make defi`. The portfolio script calls the vault directly and needs no adapter.

### Handling failures

Each external read supports a `try_` prefix. Check success before unpacking a multiword result.

```python
feed = msg.args[0]
ok, result = chainlink.try_latest(feed)
if ok:
    price, updated = result
    price, updated
else:
    'feed unavailable'
```

A failed call, missing code, malformed reply or out-of-range result gives `(False, 0)` for these reads. The strict forms raise error 22 for failed reads or 5 for overflow. Bad inputs, missing EVM context and resource limits still stop execution. Numeric results must fit a signed 256-bit integer except for the explicit unlimited-value mappings above. The [host](../ingots/cobra_evm/src/reads.fe) allows up to 100,000 gas for token reads and `chainlink.decimals`, and 1,000,000 for other market and adapter reads. A complex position can exceed that budget.

## Arithmetic

All helpers below accept nonnegative integers. Out-of-range answers and division by zero raise errors. Products in ratio calculations keep their full precision until division.

| Call | Rounding and units |
| --- | --- |
| `scale(n, old, new)`, `scale_up(n, old, new)` | Convert between 0–76 decimal places. Round down or up when discarding digits |
| `min_out(quote, bps)` | Round `quote × (10000 − bps) / 10000` up |
| `max_in(quote, bps)` | Round `quote × (10000 + bps) / 10000` down |
| `price_impact(expected, actual)` | Adverse shortfall relative to positive `expected` in basis points, rounded up. Improvements give zero |
| `wad_mul(x, y)`, `wad_div(x, y)` | Multiply or divide at a scale of 10¹⁸, rounding down |
| `ray_mul(x, y)`, `ray_div(x, y)` | Multiply or divide at a scale of 10²⁷, rounding down |
| `sqrt(x)`, `clamp(x, low, high)` | Integer square root rounded down, or value constrained to an inclusive ordered interval |

Both tolerance functions accept 0–10,000 basis points. For example, a 0.5% tolerance on 197 units permits losing 0.985 units. `min_out(197, 50)` returns 197 because losing one whole unit would exceed the tolerance. See also [units and muldiv](ethereum.md#calculate-amounts).

### Scale a token balance

A six-decimal token and an 18-decimal token can share a scale for arithmetic. Converting the scale does not convert the currency. Round down for a credit and up for the amount needed to cover a liability.

```python
debt = units('1.0000001', 18)
scale(debt, 18, 6), scale_up(debt, 18, 6)
# => (1000000, 1000001)
```

### Apply a fixed-point index

A lending index of 1.025 means 100 units of principal correspond to 102.5 units at this index. Here both numbers have 27 decimals. Use `wad_mul` for the same operation with 18 decimals. Verify the target protocol's rounding rules before comparing balances.

```python
principal = units('100', 27)
index = units('1.025', 27)
balance = ray_mul(principal, index)
format_units(scale(balance, 27, 6), 6), ray_div(balance, index) == principal
# => ('102.500000', True)
```

### Compare an offer with a reference

The first result is the smallest acceptable output when the reference is 10,000 units and the tolerance is 40 basis points. The next two results measure the shortfall in the quote and whether it clears the floor.

```python
reference, offered = 10_000, 9_955
floor = min_out(reference, 40)
floor, price_impact(reference, offered), offered >= floor
# => (9960, 45, False)
```

## Trade policies

[CobraTrader](../ingots/cobra_defi/src/trader.fe) is a separate Fe contract. Its deployer is the only owner. Construction fixes the interpreter and [V2 factory](https://developers.uniswap.org/docs/protocols/v2/deployments). The owner supplies a precompiled policy and the following order.

```solidity
function swap(bytes calldata policy, address input, address via, address output,
              uint256 amount, uint256 minimum, uint256 deadline)
    external returns (uint256 received);
```

1. The owner controls the amount, tokens, route, positive minimum and Unix deadline. Use the zero address for a direct pair or one distinct intermediate token for two hops. A separate token approval to the trader covers the input.
2. The trader looks up the pairs through its factory, checks token order and computes the quote. It rejects expired orders and quotes below the owner's minimum.
3. It calls `executeWithArgs` through `STATICCALL` with a 5,000,000 gas cap. In the policy, `msg.sender` is the trader. The eight arguments are `owner, input, via, output, amount, quote, minimum, deadline`. A policy must return a positive integer at most equal to the quote. It can raise the required minimum or veto the order. A boolean, a failed assertion or a lower-than-required quote reverts the swap.
4. Input moves from the owner to the first pair. An intermediate output goes to the next pair. The last pair pays the owner. The trader checks the exact owner debit and credit. Failure of either leg reverts the whole swap, including the input transfer. A separate earlier approval remains in place.

[The basic policy](../examples/trade_policy.cobra) returns a floor in the output token's base units. Notice how approval names `msg.sender`, the trader that called the interpreter.

```python
owner, token_in, via, token_out, amount, quote, minimum, deadline = msg.args
assert block.timestamp <= deadline <= block.timestamp + 10 minutes
assert erc20.balance_of(token_in, owner) >= amount
assert erc20.approved(token_in, owner, msg.sender, amount)
assert quote >= minimum
minimum
```

[The oracle policy](../examples/oracle_policy.cobra) restricts routes on Ethereum, checks [ETH, DAI and USDC feed addresses](https://github.com/bgd-labs/aave-address-book/blob/main/src/ChainlinkEthereum.sol), applies age limits and computes an independent floor from two prices. The sample uses 150 basis points and treats WETH as ETH. Its feed choices, ages and tolerance are specific to this demonstration.

The owner chooses the policy on each call. It cannot constrain future owner decisions or grant a third party trading rights. This version assumes trusted contracts, standard ERC-20 balance changes and standard 30 bp V2 pairs. Fee-on-transfer and rebasing tokens, native ETH, V3 execution and arbitrary router calls are outside its scope.

## Fork measurements

Run `make compare` for deterministic local fixtures. With `FORK_RPC_URL` set, `make fork` also checks the hash of Ethereum block **26,697,252** and runs [the fork test](../tests/mainnet.py) on Anvil. The test simulates a funded account, wrapping ETH, approval and two successive swaps. Both policies start from the same snapshot. Gas below covers each swap call, including calldata and execution of the precompiled policy. Wrapping, approval and deployment are separate.

| Input | Route | Amount received | Basic policy gas | Oracle policy gas |
| --- | --- | ---: | ---: | ---: |
| 0.1 WETH | WETH → DAI | 152.609131040587207659 DAI | 223,697 | 416,987 |
| 0.1 WETH | WETH → DAI → USDC | 151.789628 USDC | 277,664 | 474,179 |

A separate 100 WETH order had a 140,000 DAI minimum. The basic policy allowed it at **145,324.256705304137431700 DAI**. The oracle policy rejected the same funded order before transferring input. These are historical simulations. No funds moved on Ethereum.
