import { readFileSync } from 'node:fs'
import { createCustomCommon, Mainnet, Hardfork } from '@ethereumjs/common'
import { createEVM } from '@ethereumjs/evm'
import { createAddressFromBigInt as address, bytesToHex, hexToBytes } from '@ethereumjs/util'

function artifact(name) {
  const hex = readFileSync('../out/evm/' + name + '.bin', 'utf8').trim()
  if (!/^(?:[0-9a-f]{2})+$/i.test(hex)) throw Error('Malformed bytecode for ' + name)
  return '0x' + hex
}

// Use the constructor's return bytes, including both immutable addresses.
// Simulations must install exactly this code at exactly this address. Moving it
// to a different address would select delegated execution.
const compiler = artifact('CobraCompiler.runtime')
const compilerAddress = '0x' + '56'.repeat(20)
const common = createCustomCommon({ chainId: 31337 }, Mainnet, { hardfork: Hardfork.Osaka })
const evm = await createEVM({ common })
await evm.stateManager.putCode(address(BigInt(compilerAddress)), hexToBytes(compiler))
const created = await evm.runCall({
  caller: address(0xcafen), gasLimit: 30000000n,
  data: hexToBytes(artifact('CobraShared') + compilerAddress.slice(2).padStart(64, '0')),
})
if (created.execResult.exceptionError || !created.createdAddress) {
  throw Error('CobraShared deployment failed: ' + created.execResult.exceptionError?.error)
}
const reader = bytesToHex(await evm.stateManager.getCode(created.createdAddress))
export const contracts = { compiler, compilerAddress, reader, readerAddress: created.createdAddress.toString() }
