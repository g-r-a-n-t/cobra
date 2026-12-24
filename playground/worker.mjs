import { run } from './runtime.mjs'

self.onmessage = async ({ data }) => {
  try {
    self.postMessage(await run(CONTRACTS, data.source, data.args))
  } catch (err) {
    self.postMessage({ error: { message: err.message } })
  }
}
