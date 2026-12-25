import { readFileSync } from 'node:fs'

function sample(name, title, icon, args = '', hint = '', network = 'local') {
  const source = readFileSync('../examples/' + name + '.cobra', 'utf8').trimEnd()
  return { name, title, icon, source, args, hint, network }
}

export const examples = [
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
    args: '50', hint: 'Slippage tolerance in basis points. Try 100 for 1%.',
  },
  sample('compare_routes', 'Compare routes', 'Route'),
  sample('portfolio', 'Token balances', 'Wallet'),
  sample('swap_check', 'Swap approval', 'ShieldCheck'),
  sample('fees', 'Trading fees', 'Percent'),
  sample('split', 'Split a payment', 'Split'),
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
    args: '', hint: '',
  },
  sample('squares', 'Comprehensions', 'Brackets'),
  sample('scores', 'Dictionaries', 'Braces'),
  sample('factorial', 'Recursion', 'Repeat2'),
  sample('check_in', 'State fields', 'Database'),
  sample('minimum', 'Arguments', 'ListOrdered', '2000, 50', 'Quote in base units, then tolerance in basis points.'),
  sample('live_usdc', 'USDC supply now', 'Radio', '',
    'The block and USDC supply update when you run on latest.', 'live'),
  sample('live_usdc_v3_pools', 'USDC in V3 pools', 'Layers3', '',
    'WETH, DAI, USDT and WBTC pools across four fee tiers; a selected-pool total.', 'live'),
  sample('live_pool_tick_spacing', 'V3 pool raw read', 'ListFilter', '',
    'Calls tickSpacing() with ABI calldata on a mainnet V3 pool.', 'live'),
  sample('erc1271_signature', 'Wallet signature', 'ShieldCheck', '0',
    'Set the contract wallet address, then replace the sample digest and signature.', 'live'),
  sample('erc20_metadata_bytes', 'Token metadata bytes', 'FileCode2',
    '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48',
    'Reads name, symbol and decimals from mainnet USDC; text is shown as escaped bytes.', 'live'),
  sample('revert_inspector', 'Revert inspector', 'ScanSearch', '0',
    'Set the target address and edit fail() to the method you want to inspect.', 'live'),
  sample('ef_tracked_holdings', 'EF tracked holdings', 'Wallet', '',
    'One USD total. Empty arguments exclude staking; supply the 34 tracked validators’ balance in wei to include it.', 'live'),
]
