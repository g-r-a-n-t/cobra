[Cobra](../README.md) / [Documentation](README.md)

# Programmable transactions

A [CobraExecutor](raw-calls.md) transaction carries a compiled script and its arguments. The executor can branch on a contract’s return data or a balance change, then make further calls in the same transaction.

The [vault migration script](../examples/move_vault.cobra) chooses a destination after redeeming shares. Each migration can use a different program on the same executor.

## Execution timing

| Operation | Request | When Cobra evaluates the script |
| --- | --- | --- |
| A quote | A read through `eth_call` | At the block you select |
| One fixed action | A transaction to a specific protocol | Cobra chooses the target and arguments before signing |
| A conditional action | A transaction to your `CobraExecutor` containing the program and inputs | During execution, using the results of earlier calls |
| An action from an existing contract | A request to a host that authorizes and delegates the program | During execution, with the host's permissions |

A direct protocol call avoids interpreter overhead when the protocol already handles the required checks and sequencing. Cobra adds control flow between calls. The sender pays gas for calldata, interpretation and protocol calls. See [gas measurements](gas.md) and [execution modes](modes.md).

## ERC-4626 vault migration

The executor holds the source shares. Its owner submits the transaction. Each vault sees the executor as `msg.sender`.

1. Validate the deadline, share amount and minimums.
2. Redeem the shares. The increase in the executor’s token balance is the amount available for deposit.
3. Read the preferred vault’s deposit limit for the executor. A limit of `-1` represents unlimited capacity.
4. Select the destination and its minimum share amount. Check that the destination accepts the source vault’s underlying token.
5. Approve and deposit the proceeds. Check that the allowance is zero, the token balance equals its starting value and the new shares meet the minimum.

```cobra
capacity = erc4626.max_deposit(preferred, owner)
use_preferred = capacity == -1 or capacity >= received
vault = preferred if use_preferred else backup
minimum = min_preferred if use_preferred else min_backup
```

## Vault routing and rollback

The [EVM test](../tests/modes.py) varies the assets paid out for 50 source shares. The preferred vault accepts up to 100 assets. The minimums are 100 preferred shares and 140 backup shares. Both [test vaults](../tests/vault_fixture.fe) mint one share per asset.

| Assets received | Destination | Result |
| --- | --- | --- |
| 100 | Preferred | 100 shares minted at the deposit limit |
| 150 | Backup | 150 shares minted |
| 50 | Preferred | Reverts because 50 shares fall below the minimum of 100 |

The test checks balances and allowances after each transaction. On failure the executor retains its source shares and neither destination receives assets. The executor’s seven pre-existing asset units remain untouched in every case. The sender pays gas on reverts.

## Compile executor calldata

Select **Examples → Vault migration**. Enter the arguments in this order.

| Input | Meaning |
| --- | --- |
| `source` | Address of the vault whose shares the executor holds |
| `preferred` | Address of the preferred destination vault |
| `backup` | Address of the fallback vault |
| `shares` | Source shares to redeem, in raw source share units |
| `min_preferred` | Minimum new shares in the preferred vault's units |
| `min_backup` | Minimum new shares in the backup vault's units |
| `deadline` | Last acceptable Unix timestamp in seconds |

The following arguments use local test addresses. Run `make compare` to execute the routing and rollback tests on an isolated EVM.

```text
0x8002, 0x8003, 0x8004, 50, 100, 140, 4102444800
```

**Compile** encodes `execute(bytes,int256[])` locally. **Bytecode** shows the compiled script. **Output** includes the function selector, script and argument array. Compilation makes no calls to the vaults.

The transaction targets the owner’s [CobraExecutor](raw-calls.md) with zero ETH. Simulate the request from the owner’s address before signing. A [delegating host](modes.md#delegatecall) defines its own authorization and calldata format.

## Assumptions and limits

The script assumes trusted ERC-4626 vaults with the same underlying ERC-20. The token must return a boolean for `approve`, consume exact allowances and have no transfer taxes or rebasing. The initial allowance must be zero.

The backup is used only when the preferred vault lacks capacity. A failed deposit reverts the transaction. The script checks the `raw_call` success flag, reply length and return values, then verifies balances independently. Review the script, inputs and addresses before authorizing execution. The contracts are experimental and unaudited.
