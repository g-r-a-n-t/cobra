import assert from 'node:assert/strict'
import test from 'node:test'
import { contracts } from './contracts.mjs'
import { examples } from './examples.mjs'
import { run } from './runtime.mjs'

const execute = (source, args = '') => run(contracts, source, args)

const answers = {
  swap_quote: "{'expected_usdc': '2490.017452', 'minimum_usdc': '2477.567365', 'slippage_bps': 50}",
  compare_routes: "['two hops', 'direct', 'direct']",
  portfolio: "{'0x0000000000000000000000000000000000001001': '2500.000000', '0x0000000000000000000000000000000000001002': '2.000000000000000000'}",
  swap_check: '497500000000000000',
  fees: "{'fee': '0.000075000000000000', 'net': '0.024925000000000000'}",
  split: "['33.333334', '33.333333', '33.333333']",
  price_feed: "{'eth_usd': '2500.00000000', 'age_seconds': 30}",
  squares: '165',
  scores: "['Ada', 'Sol']",
  factorial: '3628800',
  check_in: '1',
  minimum: '1990',
}

for (const { name, source, args } of examples) {
  test(name, async () => {
    const result = await execute(source, args)
    assert.equal(result.error, undefined)
    assert.equal(result.output, answers[name])
    assert.deepEqual([...result.image.slice(0, 3)], [67, 66, 1])
    assert.ok(result.compileGas > 0 && result.runGas > 0)
  })
}

test('compilation and replay point into the original source', async () => {
  const syntax = await execute("'x'\n(7 + )")
  const runtime = await execute('a = 2\nif a:\n x = 5\nx // 0')
  const position = ({ error: e }) => [e.code, e.byte, e.line, e.column]
  assert.deepEqual(position(syntax), [1, 9, 2, 6])
  assert.deepEqual(position(runtime), [6, 21, 4, 3])
  assert.equal(syntax.image, undefined)
  assert.ok(runtime.image)
})

test('changing arguments preserves the compiled v1 image and signed precision', async () => {
  const low = -(1n << 255n)
  const high = -low - 1n
  const a = await execute('msg.args', low + ', 0x10, ' + high)
  const b = await execute('msg.args')
  assert.equal(a.output, '(' + low + ', 16, ' + high + ')')
  assert.equal(b.output, '()')
  assert.deepEqual(a.image, b.image)
  assert.equal(Buffer.from(a.image).toString('hex'), '434201004200000e0000')
  assert.equal((await execute('x = 1')).output, '')
  for (const bad of ['2.1', '1,,2', '1,', String(high + 1n), String(low - 1n)]) {
    await assert.rejects(execute('msg.args', bad), /Argument/)
  }
})

test('enforce input limits before calling the contracts', async () => {
  const inputs = Array(64).fill('1').join(',')
  assert.equal((await execute('sum(msg.args)', inputs)).output, '64')
  await assert.rejects(execute('msg.args', inputs + ',2'), /64 arguments/)
  assert.equal((await execute('1#' + ' '.repeat(4094))).output, '1')
  await assert.rejects(execute('1#' + ' '.repeat(4093) + 'é'), /4,096 bytes/)
})

test('sample balances, missing code and local state', async () => {
  const context = await execute('chain.id, msg.sender, msg.sender.balance, block.timestamp')
  assert.equal(context.output, '(31337, 51966, 3000000000000000000, 1700000000)')
  assert.equal((await execute('erc20.try_balance_of(0x1003, 1)')).output, '(False, 0)')
  assert.equal((await execute('erc20.balance_of(0x1003, 1)')).error.code, 22)
  assert.equal((await execute('state.counter += 1\nstate.counter')).output, '1')
  assert.equal((await execute('state.counter')).output, '0')
})

test('a stack limit points to the first operand over budget', async () => {
  const tuple = '(' + '1,'.repeat(64) + ')'
  assert.equal((await execute('len(' + tuple + ')')).output, '64')
  const source = '1 + len(' + tuple + ')'
  const { error } = await execute(source)
  assert.equal(error.code, 4)
  assert.equal(error.byte, source.lastIndexOf('1'))
})
