import { run } from './runtime.mjs'

self.onmessage = async ({ data }) => {
  try {
    self.postMessage(await run(data.contracts, data.source, data.args, data.format))
  } catch (err) {
    self.postMessage({ error: { message: err.message } })
  }
}
