import assert from 'node:assert/strict'
import test from 'node:test'
import { contracts } from './contracts.mjs'
import { examples } from './examples.mjs'
import { run } from './runtime.mjs'
import { runLive, encodeEval, decodeOutput, stateOverrides, caller, blockTag } from './live.mjs'
import { shareURL, readShare, HOSTED_PLAYGROUND } from './share.mjs'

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

for (const { name, source, args } of examples.filter(item => item.network !== 'live')) {
  test(name, async () => {
    const result = await execute(source, args)
    assert.equal(result.error, undefined)
    assert.equal(result.output, answers[name])
    assert.deepEqual([...result.image.slice(0, 3)], [67, 66, 1])
    assert.ok(result.compileGas > 0 && result.runGas > 0)
  })
}

test('share links preserve source, arguments and live context', () => {
  const payload = { source: "# café\nchain.id, block.number", args: '1, 0xabc',
    mode: 'live', from: '0xabc', block: '26700000' }
  const link = shareURL('https://cobra.example/playground#old', payload)
  assert.equal(link.startsWith('https://cobra.example/playground#cobra='), true)
  assert.deepEqual(readShare(new URL(link).hash), { v: 1, ...payload })
  const localLink = shareURL('file:///home/grant/out/cobra-playground.html', payload)
  assert.equal(localLink.startsWith(HOSTED_PLAYGROUND + '#cobra='), true)
  assert.equal(new URL(localLink).host, 'g-r-a-n-t.github.io')
  assert.equal(new URL(localLink).pathname, '/cobra/')
  assert.deepEqual(readShare(new URL(localLink).hash), { v: 1, ...payload })
  assert.equal(readShare('#other'), null)
  assert.throws(() => readShare('#cobra=bad!'), /Invalid share link/)
  assert.throws(() => shareURL('https://cobra.example/', { source: 'a'.repeat(4097) }), /too large/)
})

test('live RPC encodes Cobra and pins one block for the result', async () => {
  const calls = []
  const block = { number: '0x2a', hash: '0x' + 'ab'.repeat(32) }
  const word = n => BigInt(n).toString(16).padStart(64, '0')
  const response = '0x' + word(32) + word(2) + '3432'.padEnd(64, '0')
  const request = async (method, params) => {
    calls.push([method, params])
    return method === 'eth_chainId' ? '0x1' : method === 'eth_getBlockByNumber' ? block : response
  }
  const result = await runLive(contracts, '40 + msg.args[0]', '2',
    { request, from: '0xabc', block: '42' })
  assert.deepEqual(result, { output: '42', chainId: 1, blockNumber: 42, blockHash: block.hash })
  assert.equal(calls[1][1][0], '0x2a')
  assert.deepEqual(calls[2][1][1], { blockHash: block.hash })
  assert.equal(calls[2][1][0].from, '0x' + '0'.repeat(37) + 'abc')
  assert.equal(calls[2][1][0].data, encodeEval('40 + msg.args[0]', '2'))
  assert.deepEqual(calls[2][1][2], stateOverrides(contracts))
  assert.equal(calls[2][1][2]['0x' + '12'.repeat(20)].code, contracts.reader)
  assert.equal(decodeOutput(response), '42')
  assert.equal(blockTag(''), 'latest')
  assert.equal(caller(''), '0x' + '0'.repeat(40))
})

test('live RPC rejects wrong chain and maps Cobra failures', async () => {
  const block = { number: '0x2a', hash: '0x' + 'ab'.repeat(32) }
  const word = n => BigInt(n).toString(16).padStart(64, '0')
  const request = async method => {
    if (method === 'eth_chainId') return '0x1'
    if (method === 'eth_getBlockByNumber') return block
    const error = Error('execution reverted')
    error.data = '0xfc5ec2c0' + word(11) + word(7)
    throw error
  }
  const result = await runLive(contracts, 'assert False', '', { request })
  assert.deepEqual([result.error.code, result.error.line, result.error.column], [11, 1, 8])
  await assert.rejects(runLive(contracts, '1', '', {
    request: async method => method === 'eth_chainId' ? '0x2' : block,
  }), /Ethereum mainnet/)
  assert.throws(() => caller('0x' + 'f'.repeat(41)), /Caller/)
  assert.throws(() => blockTag('latest!'), /decimal/)
})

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
