import { editor } from './editor.mjs'
import { runLive, DEFAULT_RPC, caller, blockTag } from './live.mjs'
import { readShare, shareURL } from './share.mjs'
import { searchDocumentation } from './search.mjs'

const $ = id => document.getElementById(id)
const format = n => n == null ? '—' : n.toLocaleString('en-US')
const exampleButtons = [...document.querySelectorAll('[data-script]')]
const initial = [...EXAMPLES, { name: 'scratch', source: '', args: '', hint: '' }]
const scripts = new Map(initial.map(item => [item.name, { ...item, original: item }]))
const workerURL = URL.createObjectURL(new Blob([WORKER_SOURCE], { type: 'text/javascript' }))
let active
let job
let timer
let result
let noticeTimer
const wallets = new Map()
const settings = { mode: 'local', rpc: DEFAULT_RPC, wallet: '', from: '', block: '' }

function notice(text) {
  $('notice').textContent = text
  $('notice').hidden = false
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { $('notice').hidden = true }, 2200)
}

function registerWallet(id, name, provider) {
  if (!provider?.request || wallets.has(id)) return
  wallets.set(id, provider)
  $('wallet-provider').add(new Option(name, id))
  if (!settings.wallet) settings.wallet = id
}
window.addEventListener('eip6963:announceProvider', event => {
  const detail = event.detail
  if (detail?.info?.uuid) registerWallet(detail.info.uuid, detail.info.name, detail.provider)
})
window.dispatchEvent(new Event('eip6963:requestProvider'))
if (window.ethereum) registerWallet('legacy', 'Browser wallet', window.ethereum)

function modeFields() {
  const mode = $('execution-mode').value
  $('live-options').hidden = mode === 'local'
  $('wallet-options').hidden = mode !== 'wallet'
  $('custom-options').hidden = mode !== 'custom'
}
$('execution-mode').onchange = modeFields

function updateMode() {
  const live = settings.mode !== 'local'
  $('network-label').textContent = live ? 'Live Ethereum' : 'Local EVM'
  $('network').dataset.mode = live ? 'live' : 'local'
  $('gas').hidden = live
  $('data').hidden = live
  $('live-context').hidden = !live
  $('footer-chain').textContent = live ? 'Ethereum mainnet' : 'Chain 31337'
  $('execution-mode').value = settings.mode
  $('rpc-url').value = settings.rpc
  $('caller').value = settings.from
  $('block-number').value = settings.block
  $('wallet-provider').value = settings.wallet
  modeFields()
}

$('use-wallet-address').onclick = async () => {
  const provider = wallets.get($('wallet-provider').value)
  if (!provider) return notice('No browser wallet is available.')
  try {
    const accounts = await provider.request({ method: 'eth_requestAccounts' })
    if (accounts?.[0]) $('caller').value = accounts[0]
  } catch (err) { notice(err.message || 'Wallet did not provide an address.') }
}

$('apply-connection').onclick = () => {
  try {
    const mode = $('execution-mode').value
    if (mode !== 'local') {
      caller($('caller').value)
      blockTag($('block-number').value)
      if (mode === 'wallet' && !wallets.has($('wallet-provider').value)) {
        throw Error('No browser wallet is available.')
      }
      if (mode === 'custom' && !$('rpc-url').value.trim()) throw Error('Enter an RPC URL.')
    }
    Object.assign(settings, { mode, rpc: $('rpc-url').value.trim() || DEFAULT_RPC,
      wallet: $('wallet-provider').value, from: $('caller').value.trim(),
      block: $('block-number').value.trim() })
    $('connection').close()
    updateMode()
    execute(false)
  } catch (err) { notice(err.message) }
}

function menu(open) {
  $('workspace').classList.toggle('open', open)
  $('menu').setAttribute('aria-expanded', String(open))
  if (open) $('close-menu').focus()
}
$('menu').onclick = () => menu(true)
$('scrim').onclick = $('close-menu').onclick = () => menu(false)
let currentDoc = 'docs/README.md'
function showDoc(page = currentDoc, section = '') {
  if (!Object.hasOwn(DOC_PAGES, page)) return
  currentDoc = page
  $('docs-search').value = ''
  $('docs-content').innerHTML = DOC_PAGES[page]
  for (const button of document.querySelectorAll('.docs-menu button')) {
    button.setAttribute('aria-current', String(button.dataset.doc === page))
  }
  $('docs-content').scrollTop = 0
  if (!$('documentation').open) {
    $('documentation').showModal()
    $('docs-search').focus()
  }
  if (section) $('docs-content').querySelector('[id="' + CSS.escape(section) + '"]')?.scrollIntoView()
  menu(false)
}
function renderDocSearch(query) {
  if (!query.trim()) return showDoc()
  const { total, results } = searchDocumentation(DOC_INDEX, query)
  const content = $('docs-content')
  const heading = document.createElement('h1')
  heading.textContent = 'Search results'
  const status = document.createElement('p')
  status.setAttribute('role', 'status')
  status.textContent = total ? total + (total === 1 ? ' result' : ' results')
    + (total > results.length ? ' · showing first ' + results.length : '') : 'No matches'
  content.replaceChildren(heading, status)
  for (const entry of results) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'docs-result'
    button.dataset.doc = entry.path
    button.dataset.section = entry.section
    const location = document.createElement('span')
    location.className = 'docs-result-location'
    location.textContent = entry.pageTitle
    const title = document.createElement('strong')
    title.textContent = entry.title
    const snippet = document.createElement('span')
    snippet.className = 'docs-result-snippet'
    snippet.textContent = entry.snippet
    button.append(location, title, snippet)
    content.append(button)
  }
  content.scrollTop = 0
}
$('docs-search').oninput = event => renderDocSearch(event.target.value)
$('docs-search').onkeydown = event => {
  if (event.key === 'Enter' && $('docs-search').value.trim()) {
    event.preventDefault()
    $('docs-content').querySelector('.docs-result')?.click()
  } else if (event.key === 'Escape' && $('docs-search').value) {
    event.preventDefault()
    event.stopPropagation()
    showDoc()
  }
}
$('documentation').addEventListener('click', event => {
  const link = event.target.closest('[data-doc]')
  if (!link) return
  event.preventDefault()
  showDoc(link.dataset.doc, link.dataset.section || '')
})
for (const button of document.querySelectorAll('[data-open]')) {
  button.onclick = () => button.dataset.open === 'documentation'
    ? showDoc() : $(button.dataset.open).showModal()
}
const requestedDoc = new URLSearchParams(location.search).get('doc')
if (requestedDoc && Object.hasOwn(DOC_PAGES, requestedDoc)) {
  const section = location.hash.startsWith('#cobra=') ? '' : decodeURIComponent(location.hash.slice(1))
  showDoc(requestedDoc, section)
}
if (/Mac|iPhone|iPad/.test(navigator.platform)) $('run').querySelector('kbd').textContent = '⌘ ↵'

async function copy(text, success = 'Copied to clipboard') {
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const area = document.createElement('textarea')
    area.value = text
    document.body.append(area)
    area.select()
    const copied = document.execCommand('copy')
    area.remove()
    if (!copied) return notice('Clipboard unavailable. Select the text to copy it.')
  }
  notice(success)
}

function download(content, ext) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([content], { type: 'application/octet-stream' }))
  a.download = active.name + ext
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 10000)
}

$('save').onclick = () => download(active.source, '.cobra')
$('copy-code').onclick = () => copy(active.source)
$('download-image').onclick = () => download(result.image, '.cob')
$('copy-result').onclick = () => copy($('bytecode').hidden ? (result.error?.message ?? result.output) : $('hex').textContent)

function currentLink() {
  return shareURL(location.href, { source: active.source, args: active.args,
    mode: settings.mode === 'local' ? 'local' : 'live',
    from: settings.mode === 'local' ? '' : settings.from,
    block: settings.mode === 'local' ? '' : settings.block })
}
$('copy-link').onclick = () => {
  try {
    copy(currentLink(), location.protocol === 'https:'
      ? 'Copied to clipboard' : 'Hosted link copied; features may differ')
  } catch (err) { notice(err.message) }
}
$('tiny-link').onclick = () => {
  try {
    const link = currentLink()
    if (link.length > 5000) throw Error('This link is too long for is.gd. Copy the direct link.')
    window.open('https://is.gd/create.php?format=web&url=' + encodeURIComponent(link),
      '_blank', 'noopener,noreferrer')
  } catch (err) { notice(err.message) }
}

function tab(image) {
  $('result').hidden = image
  $('bytecode').hidden = !image
  $('show-output').setAttribute('aria-pressed', String(!image))
  $('show-image').setAttribute('aria-pressed', String(image))
  $('copy-result').disabled = image ? !result?.image : !(result?.error || result?.output)
  document.querySelector('.inspector').scrollTop = 0
}
$('show-output').onclick = () => tab(false)
$('show-image').onclick = () => tab(true)

// Preserve the exact return string for the clipboard. Only add visible line
// breaks between top-level entries, never inside a string or nested tuple.
function render(text) {
  const node = $('value')
  node.replaceChildren()
  node.classList.toggle('empty', !text)
  if (!text) {
    node.textContent = 'No value returned. End with an expression to display a result.'
    return
  }
  const multiline = text.length > 34 && /^[{[(]/.test(text)
  let depth = 0
  const parts = text.match(/'(?:\\.|[^'\\])*'|-?\d+|True|False|,\s*|./gs) || []
  parts.forEach((part, i) => {
    if ('[{('.includes(part)) {
      node.append(part)
      if (++depth === 1 && multiline) node.append('\n  ')
    } else if (']})'.includes(part)) {
      if (--depth === 0 && multiline) node.append('\n')
      node.append(part)
    } else if (multiline && depth === 1 && part.startsWith(',')) {
      node.append(',\n  ')
    } else if (/^['0-9TF-]/.test(part)) {
      const span = document.createElement('span')
      span.className = parts[i + 1] === ':' ? 'key' : part[0] === "'" ? 'str' : 'num'
      span.textContent = part
      node.append(span)
    } else node.append(part)
  })
}

function display(response, state, label) {
  result = response
  $('status').dataset.state = state
  $('state').textContent = label
  const { image, error, compileGas, runGas } = response || {}
  const total = (compileGas ?? 0) + (runGas ?? 0)
  $('total').textContent = format(total || null)
  $('compile-cost').textContent = format(compileGas)
  $('run-cost').textContent = format(runGas)
  $('compiled').style.flex = compileGas || 0
  $('executed').style.flex = runGas || 0
  $('size').textContent = image ? 'Cobra v1 · ' + image.length + ' bytes' : 'Cobra v1'
  if (settings.mode !== 'local') {
    $('live-block').textContent = response?.blockNumber == null ? '—'
      : '#' + format(response.blockNumber)
    $('live-hash').textContent = response?.blockHash || 'Run a script to select a block.'
    $('footer-chain').textContent = response?.blockNumber == null ? 'Ethereum mainnet'
      : 'Ethereum · block ' + format(response.blockNumber)
  }
  $('download-image').disabled = !image
  $('hex').textContent = image
    ? '0x' + Array.from(image, b => b.toString(16).padStart(2, '0')).join('')
    : 'Run a valid script to see the compiled image.'
  $('location').hidden = !error?.line
  if (error?.line) {
    $('location').textContent = 'Line ' + error.line + ', column ' + error.column + ' ↗'
    $('location').onclick = () => code.jump(error)
  }
  if (state === 'success') render(response.output)
  else {
    $('value').classList.remove('empty')
    $('value').textContent = error?.message || ''
  }
  tab(false)
}

function stop() {
  clearTimeout(timer)
  job?.terminate?.()
  job?.abort?.()
  job = null
  $('run').querySelector('span').textContent = 'Run'
  $('run').classList.remove('busy')
}

function execute(scroll) {
  stop()
  code.mark()
  if (!active.source.trim()) {
    display(null, 'ready', 'Enter a script to run')
    return
  }
  display(null, 'running', settings.mode === 'local' ? 'Running local EVM…' : 'Reading Ethereum…')
  $('run').querySelector('span').textContent = 'Stop'
  $('run').classList.add('busy')
  if (scroll && matchMedia('(max-width:840px)').matches) {
    document.querySelector('aside').scrollIntoView({ block: 'start' })
  }
  function finish(response) {
    stop()
    const error = response.error
    if (error?.line) code.mark(error.line)
    display(response, error ? 'error' : 'success', error
      ? (error.code ? 'Cobra error ' + error.code : 'Could not run') : 'Success')
  }
  try {
    if (settings.mode === 'local') {
      const worker = job = new Worker(workerURL)
      worker.onmessage = e => { if (worker === job) finish(e.data) }
      worker.onerror = () => {
        if (worker === job) finish({ error: { message: 'Could not start the local EVM worker.' } })
      }
      timer = setTimeout(() => finish({ error: { message: 'Run stopped after 15 seconds.' } }), 15000)
      worker.postMessage({ contracts: CONTRACTS, source: active.source, args: active.args })
    } else {
      const controller = job = new AbortController()
      const options = { rpc: settings.mode === 'custom' ? settings.rpc : DEFAULT_RPC,
        provider: settings.mode === 'wallet' ? wallets.get(settings.wallet) : null,
        from: settings.from, block: settings.block, signal: controller.signal }
      timer = setTimeout(() => {
        if (controller === job) finish({ error: { message: 'RPC call stopped after 30 seconds.' } })
      }, 30000)
      runLive(CONTRACTS, active.source, active.args, options)
        .then(response => { if (controller === job) finish(response) })
        .catch(err => {
          if (controller === job) finish({ error: { message: err.message || 'RPC call failed.' } })
        })
    }
  } catch (err) {
    finish({ error: { message: err.message } })
  }
}

function toggle() {
  if (!job) return execute(true)
  stop()
  display(null, 'ready', 'Stopped')
}

function update() {
  const dirty = active.source !== active.original.source || active.args !== active.original.args
  $('dirty').hidden = !dirty
  $('reset').disabled = !dirty
  $('bytes').textContent = format(new TextEncoder().encode(active.source).length) + ' / 4,096 bytes'
  for (const button of exampleButtons) {
    const current = button.dataset.script === active.name
    button.setAttribute('aria-current', String(current))
    if (current) button.classList.toggle('edited', dirty)
  }
}

function edited() {
  stop()
  update()
  display(null, 'ready', 'Run to see changes')
}

const code = editor($('editor'), source => {
  active.source = source
  edited()
}, (line, column) => {
  $('cursor').textContent = 'Ln ' + line + ', Col ' + column
})

function select(name, preserveMode = false) {
  menu(false)
  active = scripts.get(name)
  if (!preserveMode) {
    settings.mode = active.network === 'live' ? 'public' : 'local'
    settings.from = ''
    settings.block = ''
  }
  updateMode()
  $('filename').textContent = name + '.cobra'
  code.load(active.source)
  $('args').value = active.args
  $('hint').textContent = active.hint || 'Optional. Pass up to 64 signed integers, separated by commas.'
  update()
  execute(false)
  if (matchMedia('(max-width:840px)').matches) window.scrollTo(0, 0)
}

for (const button of exampleButtons) button.onclick = () => select(button.dataset.script)
$('args').oninput = () => {
  active.args = $('args').value
  code.mark()
  edited()
}
$('reset').onclick = () => {
  $('confirm-reset').returnValue = ''
  $('confirm-reset').showModal()
}
$('confirm-reset').onclose = event => {
  if (event.target.returnValue !== 'reset') return
  Object.assign(active, active.original)
  select(active.name)
}
$('run').onclick = toggle
document.addEventListener('keydown', event => {
  if (document.querySelector('dialog[open]')) return
  if (event.key === 'Escape') menu(false)
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.repeat) {
    event.preventDefault()
    toggle()
  }
}, true)
try {
  const shared = readShare(location.hash)
  if (shared) {
    Object.assign(scripts.get('scratch'), { source: shared.source, args: shared.args })
    Object.assign(settings, { mode: shared.mode === 'live' ? 'public' : 'local',
      from: shared.from, block: shared.block })
    select('scratch', true)
  } else select(initial[0].name)
} catch (err) {
  select(initial[0].name)
  notice(err.message)
}
