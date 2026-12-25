#!/usr/bin/env node
// Run the Cobra holdings script at one finalized Ethereum/beacon snapshot.
// The 34 indices were identified in Feend's Dec 24 EF treasury handoff.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const beacon = 'https://ethereum-beacon-api.publicnode.com'
const ef2Withdrawal = '0x020000000000000000000000c06145782f31030db1c40b203be6b0fd53410b6d'
const indices = [2233616, ...Array.from({ length: 33 }, (_, i) => 2270285 + i)]

async function get(path) {
  const response = await fetch(beacon + path, { signal: AbortSignal.timeout(20000) })
  if (!response.ok) throw Error(`Beacon API ${response.status}: ${path}`)
  return response.json()
}

const header = await get('/eth/v1/beacon/headers/finalized')
if (!header.finalized || header.execution_optimistic || !header.data?.root) {
  throw Error('Beacon API did not return a finalized, verified header.')
}
const stateRoot = header.data.header.message.state_root
const [block, validators] = await Promise.all([
  get('/eth/v2/beacon/blocks/' + header.data.root),
  get('/eth/v1/beacon/states/' + stateRoot + '/validators?id=' + indices.join(',')),
])
if (!block.finalized || block.execution_optimistic ||
    !validators.finalized || validators.execution_optimistic ||
    block.data?.message?.slot !== header.data.header.message.slot ||
    validators.data?.length !== indices.length) {
  throw Error('Beacon responses do not match the finalized header or validator set.')
}
const seen = new Set()
let stakeGwei = 0n
for (const row of validators.data) {
  const index = Number(row.index)
  if (!indices.includes(index) || seen.has(index) ||
      row.validator?.withdrawal_credentials?.toLowerCase() !== ef2Withdrawal) {
    throw Error('Tracked validator identity changed or a validator is missing.')
  }
  seen.add(index)
  stakeGwei += BigInt(row.balance)
}

const payload = block.data.message.body.execution_payload
const executionBlock = Number(payload.block_number)
const executionTime = Number(payload.timestamp)
if (!Number.isSafeInteger(executionBlock) || !Number.isSafeInteger(executionTime) ||
    !/^0x[0-9a-f]{64}$/i.test(payload.block_hash)) {
  throw Error('Beacon block has no valid execution payload.')
}

function runtime(name) {
  const code = readFileSync(resolve(root, 'out/evm', name + '.runtime.bin'), 'utf8').trim()
  if (!/^(?:[0-9a-f]{2})+$/i.test(code)) throw Error(`Build ${name} with make evm first.`)
  return '0x' + code
}
const contracts = { compiler: runtime('CobraCompiler'), interpreter: runtime('Cobra') }
const { runLive } = await import('../playground/live.mjs')
const source = readFileSync(resolve(root, 'examples/ef_tracked_holdings.cobra'), 'utf8')
const result = await runLive(contracts, source, String(stakeGwei * 1_000_000_000n),
  { block: String(executionBlock) })
if (result.error) throw Error(`Cobra ${result.error.code} at ${result.error.line}:${result.error.column}: ${result.error.message}`)
if (result.blockHash.toLowerCase() !== payload.block_hash.toLowerCase()) {
  throw Error('Execution RPC disagrees with the finalized beacon block hash.')
}
console.log(JSON.stringify({
  execution_block: result.blockNumber,
  execution_hash: result.blockHash,
  execution_time_utc: new Date(executionTime * 1000).toISOString(),
  beacon_slot: Number(block.data.message.slot),
  beacon_state_root: stateRoot,
  tracked_validator_count: seen.size,
  tracked_stake_wei: String(stakeGwei * 1_000_000_000n),
  cobra_output: result.output,
}, null, 2))
