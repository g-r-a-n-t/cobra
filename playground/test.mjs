import assert from 'node:assert/strict'
import test from 'node:test'
import { contracts } from './contracts.mjs'
import { examples } from './examples.mjs'
import { run } from './runtime.mjs'
import { runLive, encodeEval, decodeOutput, stateOverrides, caller, blockTag } from './live.mjs'
import { shareURL, readShare, HOSTED_PLAYGROUND } from './share.mjs'
import { documentation } from './documentation.mjs'
import { searchDocumentation } from './search.mjs'
import { readdirSync } from 'node:fs'

const execute = (source, args = '') => run(contracts, source, args)

test('offline documentation includes every guide, example and working internal section link', () => {
  const { menu, pages, index } = documentation()
  const guides = readdirSync('../docs').filter(name => name.endsWith('.md'))
  const sources = readdirSync('../examples').filter(name => name.endsWith('.cobra'))
  assert.deepEqual(menu.map(([, path]) => path).sort(), guides.map(name => 'docs/' + name).sort())
  assert.deepEqual(Object.keys(pages).sort(), [
    ...guides.map(name => 'docs/' + name), ...sources.map(name => 'examples/' + name),
  ].sort())
  let links = 0
  for (const [path, html] of Object.entries(pages)) {
    for (const match of html.matchAll(/<a [^>]*data-doc="([^"]+)" data-section="([^"]*)"/g)) {
      assert.ok(pages[match[1]], path + ': missing ' + match[1])
      if (match[2]) assert.ok(pages[match[1]].includes('id="' + match[2] + '"'),
        path + ': missing section ' + match[1] + '#' + match[2])
      links++
    }
  }
  assert.ok(links > 100)
  for (const entry of index) {
    assert.ok(pages[entry.path], 'Search result points to missing page: ' + entry.path)
    if (entry.section) assert.ok(pages[entry.path].includes('id="' + entry.section + '"'),
      'Search result points to missing section: ' + entry.path + '#' + entry.section)
  }
  assert.match(pages['docs/language.md'], /The Cobra language/)
  assert.doesNotMatch(Object.values(pages).join('\n'), /ethereum foundation|foundationtipjar|ef holdings/i)
})

test('documentation search finds headings, prose and code in guides and examples', () => {
  const { index } = documentation()
  const limits = searchDocumentation(index, 'RESOURCE LIMITS')
  assert.equal(limits.results[0].path, 'docs/errors.md')
  assert.equal(limits.results[0].section, 'resource-limits')
  assert.ok(searchDocumentation(index, 'raw_staticcall').total > 0)
  const source = searchDocumentation(index, 'exactInput')
  assert.ok(source.results.some(result => result.path === 'examples/v3_multihop_trade.cobra'))
  assert.match(source.results[0].snippet, /exactInput/)
  assert.equal(searchDocumentation(index, 'no such concept').total, 0)
  assert.equal(searchDocumentation(index, ' ').total, 0)
  const bounded = searchDocumentation(index, 'state', 3)
  assert.ok(bounded.total > 3)
  assert.equal(bounded.results.length, 3)
})

const answers = {
  account_snapshot: "{'address': '0x0000000000000000000000000000000000001001', 'ether': '0.000000000000000000', 'has_code': True, 'block': 1}",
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
  average: '15',
}

for (const { name, source, args } of examples.filter(item => item.network !== 'live' && item.name !== 'route_call_plan')) {
  test(name, async () => {
    const result = await execute(source, args)
    assert.equal(result.error, undefined)
    assert.equal(result.output, answers[name])
    assert.deepEqual([...result.image.slice(0, 3)], [67, 66, 1])
    assert.ok(result.compileGas > 0 && result.runGas > 0)
  })
}

test('read-only route plan compares pools and encodes unsigned router calldata', async () => {
  const plan = examples.find(item => item.name === 'route_call_plan')
  const result = await execute(plan.source, plan.args)
  assert.equal(result.error, undefined)
  const summary = result.output.split("'calldata': ")[0]
  assert.match(summary, /'route': 'via', 'quoted_output': 2579185668, 'minimum_output': 2566289740, 'quote_vs_spot_bps': 81/)
  assert.match(summary, /'to': '0x0000000000000000000000000000000000004001', 'value_wei': 0/)

  const displayedBytes = output => Buffer.from([...output.matchAll(/\\x([0-9a-f]{2})/g)]
    .map(match => parseInt(match[1], 16)))
  const encoded = displayedBytes(result.output)
  const word = offset => BigInt('0x' + encoded.subarray(offset, offset + 32).toString('hex'))
  assert.equal(encoded.subarray(0, 4).toString('hex'), '38ed1739')
  assert.equal(encoded.length, 4 + 5 * 32 + 4 * 32)
  assert.deepEqual([word(4), word(36), word(68), word(100), word(132)],
    [10n ** 18n, 2566289740n, 160n, 0xcafen, 1700000300n])
  assert.deepEqual([word(164), word(196), word(228), word(260)],
    [3n, 0x1002n, 0x1004n, 0x1001n])

  const large = await execute(plan.source, '0x4001, 100000000000000000000, 50, 0xcafe')
  assert.equal(large.error, undefined)
  assert.match(large.output.split("'calldata': ")[0], /'route': 'direct'/)
  const direct = displayedBytes(large.output)
  const directWord = offset => BigInt('0x' + direct.subarray(offset, offset + 32).toString('hex'))
  assert.equal(direct.length, 4 + 5 * 32 + 3 * 32)
  assert.deepEqual([directWord(164), directWord(196), directWord(228)],
    [2n, 0x1002n, 0x1001n])
})

test('local reader forbids state-changing raw calls', async () => {
  const result = await execute("raw_call(0x1001, abi.selector('transfer(address,uint256)'))")
  assert.equal(result.error?.code, 26)
})

test('share links preserve source, arguments and live context', () => {
  const payload = { source: "# café\nchain.id, block.number", args: '1, 0xabc',
    mode: 'live', from: '0xabc', block: '26700000' }
  const link = shareURL('https://cobra.example/playground#old', payload)
  assert.equal(link.startsWith('https://cobra.example/playground#cobra='), true)
  assert.deepEqual(readShare(new URL(link).hash), { v: 1, ...payload })
  assert.equal(new URL(shareURL('https://cobra.example/?doc=docs%2Flanguage.md', payload)).search, '')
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
