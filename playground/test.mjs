import assert from 'node:assert/strict'
import test from 'node:test'
import { createCustomCommon, Mainnet, Hardfork } from '@ethereumjs/common'
import { createEVM } from '@ethereumjs/evm'
import { createAddressFromBigInt as address, bytesToHex, hexToBytes } from '@ethereumjs/util'
import { contracts } from './contracts.mjs'
import { examples } from './examples.mjs'
import { run } from './runtime.mjs'
import { formatPlan } from './plans.mjs'
import { runLive, encodeEval, decodeOutput, stateOverrides, caller, blockTag } from './live.mjs'
import { shareURL, readShare, HOSTED_RUNNER } from './share.mjs'
import { pageURL, documentPath } from './navigation.mjs'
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

for (const { name, source, args } of examples.filter(item => item.network !== 'live' && !item.format && item.name !== 'route_call_plan')) {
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

test('a transfer exports the same calldata for the caller and the signing wallet', async () => {
  const example = examples.find(item => item.name === 'transfer_plan')
  const { source, args, format } = example
  const call = await run(contracts, source, args, 'call')
  const tx = await run(contracts, source, args, format)
  const word = n => BigInt(n).toString(16).padStart(64, '0')
  const expected = { to: '0x' + '1001'.padStart(40, '0'), value: '0x0',
    data: '0xa9059cbb' + word(0xcafe) + word(1250000) }
  assert.deepEqual(JSON.parse(call.output), expected)
  assert.deepEqual(JSON.parse(tx.output), { chainId: '0x7a69', ...expected })
  assert.deepEqual(tx.image, call.image)
  const address = (1n << 160n) - 1n
  const wei = (1n << 255n) - 1n
  const big = await run(contracts, "(msg.args[0], msg.args[1], bytes.from_hex(''))", address + ',' + wei, 'call')
  assert.deepEqual(big.plan, { to: '0x' + 'f'.repeat(40), value: '0x' + wei.toString(16), data: '0x' })
  const share = shareURL('https://cobra.example/', { source, args, format })
  assert.equal(readShare(new URL(share).hash).format, 'transaction')
  assert.throws(() => shareURL('https://cobra.example/', { source, format: 'delegate' }))
})

test('offline navigation preserves hosted documentation links, examples and script fragments', () => {
  const local = 'file:///tmp/cobra-script-runner.html'
  const hosted = 'https://cobra.example/'
  const path = documentPath('docs/modes.md', 'delegatecall')
  assert.equal(path, '?doc=docs%2Fmodes.md#delegatecall')
  for (const route of [path, '?examples', '?script=live_quotes', '?']) {
    const url = pageURL(local + '#' + route)
    assert.equal(url.search, pageURL(hosted + route).search)
    assert.equal(url.hash, pageURL(hosted + route).hash)
  }
  assert.equal(pageURL(local + '#cobra=xyz').hash, '#cobra=xyz')
})

test('runner starts with live WETH quotes and indexes both new examples', () => {
  const { pages } = documentation()
  assert.equal(examples[0].name, 'live_quotes')
  assert.equal(examples[0].network, 'live')
  for (const name of ['live_quotes', 'move_vault']) {
    assert.match(pages['docs/playground.md'], new RegExp('examples/' + name + '.cobra'))
  }
})

test('executor output encodes an image and signed arguments locally without evaluating actions', async () => {
  const sample = examples.find(item => item.name === 'move_vault')
  const args = '0x8002,0x8003,0x8004,50,100,140,4102444800'
  const { image, output, error, runGas } = await run(contracts, sample.source, args, sample.format)
  assert.equal(error, undefined)
  assert.equal(runGas, undefined)
  const word = n => BigInt.asUintN(256, BigInt(n)).toString(16).padStart(64, '0')
  const data = bytesToHex(image).slice(2).padEnd(Math.ceil(image.length / 32) * 64, '0')
  assert.equal(output, '0xa52bfb0b' + word(64) + word(96 + data.length / 2)
    + word(image.length) + data + word(7) + args.split(',').map(word).join(''))
  const signed = await run(contracts, 'state.n = msg.args[0]', '-2', 'program')
  assert.ok(signed.output.endsWith(word(-2)))
  const link = new URL(shareURL('https://cobra.example/?script=move_vault', { ...sample, args }))
  assert.equal(link.search, '')
  assert.equal(readShare(link.hash).format, 'program')
  assert.throws(() => encodeEval(sample.source, args, 'program'), /Unknown result format/)
})

test('other executor examples compile and preserve their inputs in share links', async () => {
  for (const sample of examples.filter(item => item.format === 'program' && item.name !== 'move_vault')) {
    const args = sample.inputs.map((_, index) => String(index + 1)).join(',')
    const result = await run(contracts, sample.source, args, 'program')
    assert.equal(result.error, undefined)
    assert.ok(result.output.startsWith('0xa52bfb0b'))
    const link = new URL(shareURL('https://cobra.example/?examples', { ...sample, args }))
    assert.equal(link.search, '')
    assert.equal(readShare(link.hash).args, args)
  }
})

test('builder validates the final tuple and forbids effects before execution', async () => {
  const prefix = 'b = abi.word(1)\nfor i in range(5):\n    b = b + b\n'
  const limit = await run(contracts, prefix + '(1, 0, b)', '', 'call')
  assert.equal(limit.plan.data, '0x' + '1'.padStart(64, '0').repeat(32))
  for (const [source, code] of [
    [prefix + "(1, 0, b + bytes.from_hex('ff'))", 4],
    ["(1, 2)", 15], ["[1, 0, bytes.from_hex('')]", 15], ["(1, 0, 'text')", 15],
    ["(True, 0, bytes.from_hex(''))", 15], ["(1, False, bytes.from_hex(''))", 15],
    ["(0, 0, bytes.from_hex(''))", 20], ["(2**160, 0, bytes.from_hex(''))", 20],
    ["(1, -1, bytes.from_hex(''))", 19], ["(1, state.n, bytes.from_hex(''))", 28],
    ["raw_call(1, bytes.from_hex(''))\n(1, 0, bytes.from_hex(''))", 26],
  ]) {
    const result = await run(contracts, source, '', 'call')
    assert.equal(result.error?.code, code, source)
    assert.equal(result.plan, undefined)
  }
})

test('live overrides run source with direct permissions even in a non-static eth_call', async () => {
  const common = createCustomCommon({ chainId: 1 }, Mainnet, { hardfork: Hardfork.Osaka })
  const evm = await createEVM({ common })
  const request = async (method, params) => {
    if (method === 'eth_chainId') return '0x1'
    if (method === 'eth_getBlockByNumber') return { number: '0x100', hash: '0x' + '11'.repeat(32) }
    assert.equal(method, 'eth_call')
    const [{ to, data, gas, from }, , overrides] = params
    for (const [addr, { code }] of Object.entries(overrides)) {
      await evm.stateManager.putCode(address(BigInt(addr)), hexToBytes(code))
    }
    const { execResult } = await evm.runCall({
      to: address(BigInt(to)), caller: address(BigInt(from)), data: hexToBytes(data), gasLimit: BigInt(gas),
    })
    const output = bytesToHex(execResult.returnValue)
    if (execResult.exceptionError) throw Object.assign(Error('reverted'), { data: output })
    return output
  }
  const source = "(msg.sender, chain.id, bytes.from_hex('0001'))"
  const result = await runLive(contracts, source, '', { request, from: '0xcafe', format: 'call' })
  assert.deepEqual(result.plan, { to: caller('0xcafe'), value: '0x1', data: '0x0001' })
  const denied = await runLive(contracts, "raw_call(1, bytes.from_hex(''))", '', { request })
  assert.equal(denied.error?.code, 26)
})

test('live transaction export only requests reads and validates the complete ABI result', async () => {
  const word = n => BigInt(n).toString(16).padStart(64, '0')
  const raw = '0x' + word(17) + word(1) + word(96) + word(2) + '00ff'.padEnd(64, '0')
  const calls = []
  const request = async (method, params) => {
    calls.push(method)
    if (method === 'eth_chainId') return '0x1'
    if (method === 'eth_getBlockByNumber') return { number: '0x100', hash: '0x' + '11'.repeat(32) }
    assert.equal(method, 'eth_call')
    assert.equal(params[0].data.slice(0, 10), '0xb3440aba')
    return raw
  }
  const result = await runLive(contracts, "(17, 1, bytes.from_hex('00ff'))", '', { request, format: 'transaction' })
  assert.deepEqual(calls, ['eth_chainId', 'eth_getBlockByNumber', 'eth_call'])
  assert.deepEqual(JSON.parse(result.output), {
    chainId: '0x1', to: '0x' + '11'.padStart(40, '0'), data: '0x00ff', value: '0x1',
  })
  for (const bad of [raw.slice(0, -2), raw + '00', raw.slice(0, -1) + '1', raw.replace(word(96), word(64)),
    raw.replace(word(17), word(1n << 160n)), raw.replace(word(2), word(1025))]) {
    assert.throws(() => formatPlan(bad, 'call', 1), /Invalid Cobra call plan/)
  }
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
  assert.equal(localLink.startsWith(HOSTED_RUNNER + '#cobra='), true)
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
  assert.deepEqual(calls[2][1][2][contracts.readerAddress], { code: contracts.reader })
  assert.equal(calls[2][1][0].to, contracts.readerAddress)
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
  assert.equal((await execute('state.counter += 1\nstate.counter')).error.code, 28)
  assert.equal((await execute('state.counter')).error.code, 28)
})

test('a stack limit points to the first operand over budget', async () => {
  const tuple = '(' + '1,'.repeat(64) + ')'
  assert.equal((await execute('len(' + tuple + ')')).output, '64')
  const source = '1 + len(' + tuple + ')'
  const { error } = await execute(source)
  assert.equal(error.code, 4)
  assert.equal(error.byte, source.lastIndexOf('1'))
})
