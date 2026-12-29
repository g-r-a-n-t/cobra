import { readFileSync } from 'node:fs'

function sample(name, title, icon, args = '', hint = '', network = 'local', section = 'language') {
  const source = readFileSync('../examples/' + name + '.cobra', 'utf8').trimEnd()
  return { name, title, icon, source, args, hint, network, section }
}

function program(name, title, icon, hint, inputs = []) {
  return { ...sample(name, title, icon, '', hint, 'offline', 'program'), format: 'program', inputs }
}

export const examples = [
  sample('live_quotes', 'WETH quotes', 'ArrowLeftRight', '',
    'Compare USDC output for 1 WETH on Uniswap and SushiSwap.', 'live'),
  program('move_vault', 'Vault migration', 'Route',
    'Route redemption proceeds by vault capacity and enforce a minimum share amount.',
    ['source vault', 'preferred vault', 'backup vault', 'shares', 'preferred minimum', 'backup minimum', 'Unix deadline']),
  program('eth_drawdown', 'ETH drawdown', 'ChartNoAxesCombined',
    'Measure the drop in basis points from the highest ETH/USD price recorded by the executor.'),
  program('v3_multihop_trade', 'Two-hop V3 swap', 'ArrowLeftRight',
    'Approve the input, execute the swap and verify the recipient’s balance increase.',
    ['router', 'input token', 'middle token', 'output token', 'first fee', 'second fee', 'recipient', 'amount in', 'minimum out', 'Unix deadline']),
  sample('account_snapshot', 'Inspect an account', 'ScanSearch', '0x1001',
    'Read the balance, contract code flag and block number for an address.', 'local', 'read'),
  sample('portfolio', 'Token balances', 'Wallet', '', 'Format each token balance with its own decimals.', 'local', 'read'),
  {
    name: 'swap_quote', title: 'Swap quote', icon: 'ArrowLeftRight',
    source: [
      '# Quote WETH for USDC on a local V2 pool',
      'pool = 0x2001',
      'amount = 1 ether',
      'tolerance = msg.args[0]  # basis points',
      '',
      'usdc, weth, _ = uniswap_v2.reserves(pool)',
      'quote = uniswap_v2.quote(amount, weth, usdc)',
      'minimum = min_out(quote, tolerance)',
      '',
      '{',
      "    'expected_usdc': format_units(quote, 6),",
      "    'minimum_usdc': format_units(minimum, 6),",
      "    'slippage_bps': tolerance,",
      '}',
    ].join('\n'),
    args: '50', hint: 'Slippage tolerance in basis points (100 = 1%).',
    section: 'markets',
  },
  sample('compare_routes', 'Compare routes', 'Route', '', 'Compare net output at three gas prices.', 'local', 'markets'),
  { ...sample('transfer_plan', 'Build a transfer', 'FileCode2', '0x1001, 0xcafe, 1250000',
    'Encode a transfer from the token address, recipient and amount in base units.', 'local', 'markets'),
    format: 'transaction' },
  sample('route_call_plan', 'Call plan preview', 'FileCode2',
    '0x4001, 1000000000000000000, 50, 0xcafe',
    'Compare direct and two-hop quotes and encode the router call.', 'local', 'markets'),
  sample('swap_check', 'Swap approval', 'ShieldCheck', '', 'Check balance and allowance before setting a minimum output.', 'local', 'markets'),
  sample('fees', 'Trading fees', 'Percent', '', '', 'local', 'markets'),
  sample('split', 'Split a payment', 'Split', '', 'Distribute the remainder of an equal split in token base units.'),
  {
    name: 'price_feed', title: 'Price feed', icon: 'ChartNoAxesCombined',
    source: [
      '# Require a recent ETH / USD oracle update',
      'price, updated = chainlink.latest(0x3001)',
      'age = block.timestamp - updated',
      'assert 0 <= age <= 1 hour',
      '',
      "{'eth_usd': format_units(price, 8), 'age_seconds': age}",
    ].join('\n'),
    args: '', hint: '', section: 'markets',
  },
  sample('squares', 'Comprehensions', 'Brackets'),
  sample('scores', 'Dictionaries', 'Braces', '', 'Total scores by name and filter the results.'),
  sample('factorial', 'Recursion', 'Repeat2', '', 'Compute a factorial with a recursive function.'),
  sample('average', 'Arguments', 'ListOrdered', '12, 19, 16', 'Compute the integer average of the supplied values.'),
  sample('live_usdc', 'USDC supply', 'Radio', '',
    'Read total supply and format the result with six decimal places.', 'live'),
  sample('live_usdc_v3_pools', 'USDC in V3 pools', 'Layers3', '',
    'Sum balances across four token pairs and four Uniswap fee tiers.', 'live'),
  sample('live_pool_tick_spacing', 'V3 tick spacing', 'ListFilter', '',
    'Call tickSpacing() and decode the signed ABI result.', 'live'),
  sample('erc1271_signature', 'Wallet signature', 'ShieldCheck', '0',
    'Set the contract wallet address, then replace the sample digest and signature.', 'live'),
  sample('erc20_metadata_bytes', 'Token metadata bytes', 'FileCode2',
    '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48',
    'Inspect raw name and symbol bytes alongside token decimals.', 'live'),
  sample('revert_inspector', 'Revert inspector', 'ScanSearch', '0',
    'Decode Error(string), Panic(uint256) or raw revert bytes. Replace fail() with the target method.', 'live'),
]
