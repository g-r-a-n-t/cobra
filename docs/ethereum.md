[Cobra](../README.md) / [Documentation](README.md)

# Ethereum reference

## Context and inputs

In a direct call, `msg.sender` is the immediate caller and `self.address` is the contract running Cobra. Both are integers. If a vault calls the reader, the script sees the vault as `msg.sender`. A pool queried by the reader sees the reader’s address. Under the proposed [delegatecall mode](modes.md#delegatecall), the pool would see the vault instead.

During an `eth_call` simulation, set `from` to model a particular caller. A simulated address grants no authority to sign or spend.

`msg.args` is a tuple of up to 64 signed integers supplied to a [WithArgs method](contracts.md#arguments). Addresses fit in one integer. A method without arguments supplies `()`. Put values that change on each run here so the source and bytecode stay the same.

```python
owner = msg.args[0]
assert chain.id == 1
{
    'owner': hex_address(owner),
    'ether': format_units(owner.balance, 18),
    'block': block.number,
}
```

The program returns a dictionary. Choose `evalReprWithArgs` to display it. Chain reads require the EVM. The native CLI supplies zero for both addresses and can evaluate `msg.args` and the [amount helpers](#calculate-amounts) offline.

## Account and token reads

| Read | Result |
| --- | --- |
| `account.balance`, `account.has_code` | Balance in wei and whether the address has nonempty code. Try `msg.sender.balance` or `self.address.has_code`. |
| `block.number`, `block.timestamp`, `chain.id` | Block height, Unix time in seconds and chain ID. |
| `block.basefee`, `block.gaslimit`, `tx.gasprice` | Base fee per gas, block gas limit and effective transaction gas price. Prices are in wei per gas. |
| `erc20.balance_of(token, owner)`, `erc20.total_supply(token)` | Amounts in the token's smallest unit. |
| `erc20.decimals(token)` | Decimal places reported by the token. Some tokens omit this method. |
| `erc20.allowance(token, owner, spender)` | Raw remaining allowance. Use `erc20.approved(token, owner, spender, amount)` to compare the full unsigned allowance, including unlimited approvals. |
| `erc721.balance_of(token, owner)`, `erc721.owner_of(token, id)` | NFT count or the owner address for one token ID. |
| `erc1155.balance_of(token, owner, id)` | Amount held for one token ID. |

Addresses are integers. `address(x)` checks the unsigned 160-bit range and `hex_address(x)` returns the lowercase, zero-padded hex string. Account and token reads check addresses automatically. Use [portfolio.cobra](../examples/portfolio.cobra) with `evalRepr` or `executeRepr` to read a list of token balances as a dictionary.

The standard token reads use fixed selectors and `STATICCALL`, including during `commit`. Each read forwards at most 100,000 gas and expects exactly one 32-byte result. Missing code, reverts and malformed replies fail the script with error 22. A token can still report inaccurate data. Numeric results above 2²⁵⁵ − 1 raise overflow. Choose `approved` when you only need a comparison.

Every token method in the table has a fallible `try_` form. For example, `ok, balance = erc20.try_balance_of(token, owner)` gives `(True, 0)` for a successful zero balance. Missing code, a reverted call, an invalid reply or a result above the signed range gives `(False, 0)`. The fallback for `try_approved` is `(False, False)`. Bad input addresses, invalid argument types and the absence of an EVM host still stop execution. Check `ok` before relying on the value.

## Watch a portfolio

Compile [token_watch.cobra](../examples/token_watch.cobra) once. The first argument is the owner address. The remaining arguments are ERC-20 contract addresses. Each read returns a success flag and a raw token balance.

```python
owner = msg.args[0]
balances = {
    token: erc20.try_balance_of(token, owner)
    for token in msg.args[1:]
}
{
    hex_address(token): amount
    for token, (ok, amount) in balances.items()
    if ok and amount
}
```

Pass the image and the signed integer array `[owner, 0x1001, 0x1003, 0x1002]` to `executeReprWithArgs`. With the local fixtures the result contains 25,500,000 base units for `0x1001` and 35 for `0x1002`. The middle address has no code. The final comprehension omits failed reads and zero balances. Return `balances` to see which addresses failed.

The same bytecode works for a different owner or token list. Changing the owner argument leaves `msg.sender` unchanged.

## Calculate amounts

```python
amount = 0.025 ether
fee = bps(amount, 30)
format_units(amount - fee, 18)
# => '0.024925000000000000'
```

- Write `wei`, `gwei` or `ether` after a decimal literal separated by a space. Time units are `second`, `minute`, `hour`, `day` and `week`, with optional plural `s`. Literals compile to integers in wei or seconds. Up to 18 fractional digits are allowed. `1.5 hours` is 5,400 seconds. `0.1 wei` fails because it would require rounding.
- `units('25.50', 6)` returns `25500000`. `format_units(25500000, 6)` returns `'25.500000'`. Both accept 0 through 76 decimal places. Parsing rejects any loss of precision.
- `bps(amount, rate)` and `percent(amount, rate)` round down after multiplying by the rate and dividing by 10,000 or 100 respectively. `muldiv(a, b, d)` rounds down and `muldiv_up(a, b, d)` rounds up. Both keep the full 512-bit product until division. `ceildiv(a, b)` rounds the quotient up. These helpers take nonnegative integers and reject division by zero.

The [DeFi arithmetic reference](defi.md#arithmetic) covers token scaling, slippage bounds, price impact, fixed-point math and pool quotes. Try [fees.cobra](../examples/fees.cobra) locally with `./out/cobra examples/fees.cobra`.

## Check an allowance for a particular input

Suppose a router quotes 0.5 ETH for 25.50 tokens. [Check the balance and allowance](../examples/swap_check.cobra), then calculate the minimum output for a 50 basis point (0.5%) tolerance.

```python
token = 0x1001
router = 0x1003
amount = units("25.50", erc20.decimals(token))
assert erc20.balance_of(token, msg.sender) >= amount
assert erc20.approved(token, msg.sender, router, amount)

quote = 0.5 ether
tolerance_bps = 50
muldiv_up(quote, 10_000 - tolerance_bps, 10_000)
```

Replace the token and router addresses and supply your own quote. When simulating `eval` with `eth_call`, set `from` to the wallet you want to check. Each run reads the token's decimals, balance and allowance. Either failed assertion stops execution. With the sample quote, success returns **497,500,000,000,000,000 wei** (0.4975 ETH). If the calculation falls between two whole wei, `muldiv_up` rounds up to preserve the minimum.

The result is a number you can pass to a router separately. The quote can go stale. For just the yes/no allowance check, see [check_allowance.cobra](../examples/check_allowance.cobra).

## NFTs and multi-token contracts

Check ownership of one ERC-721 token and count units of an ERC-1155 token. The two standards have different ideas of a balance. Pass the owner, collection, NFT ID, multi-token contract and item ID in that order.

```python
owner, collection, nft_id, items, item_id = msg.args
ok, holder = erc721.try_owner_of(collection, nft_id)
{
    'owned_nfts': erc721.balance_of(collection, owner),
    'owns_id': holder == owner if ok else 'unknown',
    'item_count': erc1155.balance_of(items, owner, item_id),
}
```

This treats a failed ownership lookup as unknown. It keeps the balance reads strict so an incomplete inventory raises an error. For vaults, pools, prices and lending see the [DeFi reference](defi.md).
