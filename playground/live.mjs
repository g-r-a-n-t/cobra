import { argumentsFor } from './inputs.mjs'
import { messages } from './errors.mjs'
import { isBuilder, formatPlan } from './plans.mjs'

export const DEFAULT_RPC = 'https://ethereum-rpc.publicnode.com'
const ZERO = '0x' + '00'.repeat(20)
const encoder = new TextEncoder()
const decoder = new TextDecoder('utf-8', { fatal: true })

const word = n => BigInt.asUintN(256, BigInt(n)).toString(16).padStart(64, '0')
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')

export function caller(text) {
  if (!text.trim()) return ZERO
  if (!/^0x[0-9a-f]{1,40}$/i.test(text) || BigInt(text) >= 1n << 160n) {
    throw Error('Caller must be an Ethereum address.')
  }
  return '0x' + BigInt(text).toString(16).padStart(40, '0')
}

export function blockTag(text) {
  if (!text.trim()) return 'latest'
  if (!/^[0-9]{1,16}$/.test(text)) throw Error('Block must be a decimal block number.')
  const n = Number(text)
  if (!Number.isSafeInteger(n)) throw Error('Block number is too large.')
  return '0x' + n.toString(16)
}

export function encodeEval(source, inputText, format = 'read') {
  const bytes = encoder.encode(source)
  if (bytes.length > 4096) throw Error('Cobra scripts are limited to 4,096 bytes.')
  const args = argumentsFor(inputText)
  const payload = word(bytes.length) + hex(bytes).padEnd(Math.ceil(bytes.length / 32) * 64, '0')
  const selector = isBuilder(format) ? '0xb3440aba' : '0xe373d3de' // buildCallFromSource or evalReprWithArgs
  return selector + word(64) + word(64 + payload.length / 2)
    + payload + word(args.length) + args.map(word).join('')
}

export function decodeOutput(result) {
  if (!/^0x[0-9a-f]*$/i.test(result) || result.length < 130 ||
      BigInt('0x' + result.slice(2, 66)) !== 32n) throw Error('Invalid Cobra return data.')
  const size = Number(BigInt('0x' + result.slice(66, 130)))
  if (!Number.isSafeInteger(size) || size > 1048576 ||
      result.length !== 130 + Math.ceil(size / 32) * 64) throw Error('Invalid Cobra return size.')
  return decoder.decode(Uint8Array.from(result.slice(130, 130 + 2 * size).match(/../g) || [],
    h => parseInt(h, 16)))
}

function errorData(value, depth = 0) {
  if (typeof value === 'string') return /^0x[0-9a-f]+$/i.test(value) ? value : null
  if (!value || typeof value !== 'object' || depth > 3) return null
  return errorData(value.data, depth + 1) || errorData(value.error, depth + 1) ||
    errorData(value.originalError, depth + 1)
}

function cobraError(error, source) {
  const data = errorData(error)
  if (!data || !/^0xfc5ec2c0[0-9a-f]{128}$/i.test(data)) return null
  const code = Number(BigInt('0x' + data.slice(10, 74)))
  const byte = Number(BigInt('0x' + data.slice(74)))
  if (!Number.isSafeInteger(byte) || byte > encoder.encode(source).length) return null
  const prefix = decoder.decode(encoder.encode(source).subarray(0, byte))
  const lines = prefix.split('\n')
  return { code, byte, line: lines.length, column: lines.at(-1).length + 1,
    message: messages[code] || 'Unknown Cobra error.' }
}

export function stateOverrides(contracts) {
  for (const code of [contracts.reader, contracts.compiler]) {
    if (!/^0x(?:[0-9a-f]{2})+$/i.test(code)) throw Error('Invalid bundled Cobra runtime.')
  }
  return {
    [contracts.readerAddress]: { code: contracts.reader },
    [contracts.compilerAddress]: { code: contracts.compiler },
  }
}

export function httpRpc(url, signal) {
  let id = 0
  return async (method, params) => {
    if (!/^https:\/\//i.test(url) && !/^http:\/\/(?:localhost|127\.0\.0\.1)(?::\d+)?(?:\/|$)/i.test(url)) {
      throw Error('Use an HTTPS RPC endpoint (or local HTTP for development).')
    }
    const response = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
      body: JSON.stringify({ jsonrpc: '2.0', id: ++id, method, params }),
    })
    if (!response.ok) throw Error('RPC returned HTTP ' + response.status + '.')
    const data = await response.json()
    if (data.error) {
      const error = Error(data.error.message || 'RPC call failed.')
      error.data = data.error.data
      throw error
    }
    if (!Object.hasOwn(data, 'result')) throw Error('RPC response has no result.')
    return data.result
  }
}

export function walletRpc(provider) {
  if (!provider?.request) throw Error('No browser wallet provider is available.')
  return (method, params) => provider.request({ method, params })
}

export async function runLive(contracts, source, inputs, options = {}) {
  const request = options.request || (options.provider
    ? walletRpc(options.provider) : httpRpc(options.rpc || DEFAULT_RPC, options.signal))
  const data = encodeEval(source, inputs, options.format)
  const from = caller(options.from || '')
  const [chain, block] = await Promise.all([
    request('eth_chainId', []), request('eth_getBlockByNumber', [blockTag(options.block || ''), false]),
  ])
  if (BigInt(chain) !== 1n) throw Error('RPC queries require Ethereum mainnet.')
  if (!block?.number || !/^0x[0-9a-f]{64}$/i.test(block.hash || '')) {
    throw Error('RPC did not return a block and hash.')
  }
  const params = [{ to: contracts.readerAddress, from, gas: '0x1e84800', data }, { blockHash: block.hash },
    stateOverrides(contracts)]
  let result
  try { result = await request('eth_call', params) }
  catch (err) {
    const cobra = cobraError(err, source)
    if (cobra) return { error: cobra, chainId: 1, blockNumber: Number(BigInt(block.number)),
      blockHash: block.hash }
    throw Error((err.message || 'RPC call failed.') +
      ' This RPC must support eth_call state overrides and block-hash selection.')
  }
  const response = isBuilder(options.format) ? formatPlan(result, options.format, 1) : { output: decodeOutput(result) }
  return { ...response, chainId: 1,
    blockNumber: Number(BigInt(block.number)), blockHash: block.hash }
}
