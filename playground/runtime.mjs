import { createCustomCommon, Mainnet, Hardfork } from '@ethereumjs/common'
import { createEVM } from '@ethereumjs/evm'
import { Account, createAddressFromBigInt as address, bytesToHex, hexToBytes } from '@ethereumjs/util'
import { argumentsFor } from './inputs.mjs'
import { messages } from './errors.mjs'
import { isBuilder, formatPlan } from './plans.mjs'

const encoder = new TextEncoder()
const decoder = new TextDecoder()
const sender = address(0xcafen)
const block = {
  header: {
    number: 1n, timestamp: 1700000000n, gasLimit: 30000000n, baseFeePerGas: 1000000000n,
    coinbase: address(0n), difficulty: 0n, prevRandao: new Uint8Array(32),
    slotNumber: 0n, getBlobGasPrice: () => undefined,
  },
}

function word(n) {
  return BigInt.asUintN(256, BigInt(n)).toString(16).padStart(64, '0')
}

// Local fixtures answer specific selectors with fixed ABI words. All owners
// have the same sample balances. Unknown selectors revert.
function fixture(methods) {
  let code = ''
  for (const [selector, fields] of Object.entries(methods)) {
    const test = '5f3560e01c63' + selector + '1415'
    const byte = n => n.toString(16).padStart(2, '0')
    const reply = fields.map((n, i) => '7f' + word(n) + '60' + byte(i * 32) + '52').join('')
      + '60' + byte(fields.length * 32) + '5ff3'
    const skip = (code.length + test.length + reply.length) / 2 + 4
    code += test + '61' + skip.toString(16).padStart(4, '0') + '57' + reply + '5b'
  }
  return hexToBytes('0x' + code + '5f5ffd')
}

const sample = new Map([
  [0x1001n, fixture({ '313ce567': [6], '70a08231': [2500_000000], 'dd62ed3e': [1000_000000] })],
  [0x1002n, fixture({ '313ce567': [18], '70a08231': [2n * 10n ** 18n], 'dd62ed3e': [0] })],
  [0x1004n, fixture({ '313ce567': [18], '70a08231': [0], 'dd62ed3e': [0] })],
  [0x2001n, fixture({
    '0dfe1681': [0x1001], 'd21220a7': [0x1002],
    '0902f1ac': [2_500_000_000000n, 1000n * 10n ** 18n, 1699999990],
  })],
  [0x2002n, fixture({
    '0dfe1681': [0x1002], 'd21220a7': [0x1004],
    '0902f1ac': [1000n * 10n ** 18n, 2_600_000n * 10n ** 18n, 1699999990],
  })],
  [0x2003n, fixture({
    '0dfe1681': [0x1001], 'd21220a7': [0x1004],
    '0902f1ac': [2_500_000_000000n, 2_500_000n * 10n ** 18n, 1699999990],
  })],
  [0x3001n, fixture({ '313ce567': [8], 'feaf968c': [17, 2500_00000000n, 1699999970, 1699999970, 17] })],
])

export { argumentsFor } from './inputs.mjs'

// The compiler accepts bytes. The interpreter takes the image and an int256[].
function calldata(bytes, args, format) {
  const data = word(bytes.length) + bytesToHex(bytes).slice(2).padEnd(Math.ceil(bytes.length / 32) * 64, '0')
  if (!args) return hexToBytes('0xdc1bb0af' + word(32) + data) // assemble(bytes)
  // Program output carries the image and arguments into CobraExecutor.execute(bytes,int256[]).
  const selector = format === 'program' ? '0xa52bfb0b' : isBuilder(format) ? '0x87847b44' : '0x14de69e2' // buildCall or executeReprWithArgs
  return hexToBytes(selector + word(64) + word(64 + data.length / 2)
    + data + word(args.length) + args.map(word).join(''))
}

function uint(bytes) {
  return Number(BigInt(bytesToHex(bytes)))
}

function payload(bytes) {
  const size = uint(bytes.subarray(32, 64))
  if (uint(bytes.subarray(0, 32)) !== 32 || bytes.length !== 64 + 32 * Math.ceil(size / 32)) {
    throw Error('Unexpected return data from the bundled contract.')
  }
  return bytes.subarray(64, 64 + size)
}

function failure(result, source, offsets) {
  const data = result.returnValue
  if (data.length !== 68 || bytesToHex(data.subarray(0, 4)) !== '0xfc5ec2c0') {
    throw Error('EVM stopped (' + result.exceptionError.error + ').')
  }
  const code = uint(data.subarray(4, 36))
  const at = uint(data.subarray(36))
  // Only the second call reports an instruction index. Map it through the
  // compiler packet, which has a two-byte source position per instruction.
  const byte = offsets ? (at * 2 < offsets.byteLength ? offsets.getUint16(at * 2) : 0) : at
  const lines = decoder.decode(source.subarray(0, byte)).split('\n')
  return { code, byte, line: lines.length, column: lines.at(-1).length + 1,
    message: messages[code] || 'Unknown Cobra error.' }
}

export async function run(contracts, source, inputs, format = 'read') {
  const compiler = address(BigInt(contracts.compilerAddress))
  const interpreter = address(BigInt(contracts.readerAddress))
  const bytes = encoder.encode(source)
  if (bytes.length > 4096) throw Error('Cobra scripts are limited to 4,096 bytes.')
  const args = argumentsFor(inputs)
  const common = createCustomCommon({ chainId: 31337 }, Mainnet, { hardfork: Hardfork.Osaka })
  const evm = await createEVM({ common })
  const state = evm.stateManager
  await state.putAccount(sender, new Account(0n, 3n * 10n ** 18n))
  await state.putCode(compiler, hexToBytes(contracts.compiler))
  if (format !== 'program') {
    await state.putCode(interpreter, hexToBytes(contracts.reader))
    for (const [id, code] of sample) await state.putCode(address(id), code)
  }

  async function call(to, data) {
    const result = await evm.runCall({
      to, data, caller: sender, block, gasPrice: 2000000000n, gasLimit: 16000000n, isStatic: true,
    })
    return result.execResult
  }
  const compiled = await call(compiler, calldata(bytes))
  const stats = { compileGas: Number(compiled.executionGasUsed) }
  if (compiled.exceptionError) return { ...stats, error: failure(compiled, bytes) }

  const packet = payload(compiled.returnValue)
  const size = uint(packet.subarray(0, 2))
  const image = packet.slice(2, 2 + size)
  if (format === 'program') return { ...stats, image, output: bytesToHex(calldata(image, args, format)) }
  const offsets = new DataView(packet.buffer, packet.byteOffset + 2 + size, packet.length - 2 - size)
  const result = await call(interpreter, calldata(image, args, format))
  stats.image = image
  stats.runGas = Number(result.executionGasUsed)
  if (result.exceptionError) return { ...stats, error: failure(result, bytes, offsets) }
  if (isBuilder(format)) return { ...stats, ...formatPlan(bytesToHex(result.returnValue), format, 31337) }
  return { ...stats, output: decoder.decode(payload(result.returnValue)) }
}
