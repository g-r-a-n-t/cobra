import { readFileSync } from 'node:fs'

function runtime(name) {
  const hex = readFileSync('../out/evm/' + name + '.runtime.bin', 'utf8').trim()
  if (!/^(?:[0-9a-f]{2})+$/i.test(hex)) throw Error('Malformed runtime for ' + name)
  return '0x' + hex
}

export const contracts = { compiler: runtime('CobraCompiler'), interpreter: runtime('Cobra'),
  reader: runtime('CobraReader') }
