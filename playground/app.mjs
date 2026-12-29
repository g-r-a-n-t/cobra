import { argumentsFor } from './inputs.mjs'
import { pageURL, visitPage, documentPath } from './navigation.mjs'
import { editor } from './editor.mjs'
import { runLive, DEFAULT_RPC, caller, blockTag } from './live.mjs'
import { readShare, shareURL } from './share.mjs'
import { searchDocumentation } from './search.mjs'

const $ = id => document.getElementById(id)
const format = n => n == null ? '—' : n.toLocaleString('en-US')
const exampleButtons = [...document.querySelectorAll('[data-script]')]
const initial = [...EXAMPLES, { name: 'scratch', source: '', args: '', hint: '', network: 'live' }]
const scripts = new Map(initial.map(item => {
  const original = { format: 'read', ...item }
  return [item.name, { ...original, original }]
}))
const workerURL = URL.createObjectURL(new Blob([WORKER_SOURCE], { type: 'text/javascript' }))
let active
let job
let timer
let result
let noticeTimer
const wallets = new Map()
const settings = { mode: 'public', rpc: DEFAULT_RPC, wallet: '', from: '', block: '' }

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
  const program = active.format === 'program'
  $('network').hidden = program
  $('network-label').textContent = live ? 'Ethereum' : 'Local EVM'
  $('network').dataset.mode = live ? 'live' : 'local'
  $('gas').hidden = live || program
  $('data').hidden = live || program
  $('live-context').hidden = !live || program
  $('footer-chain').textContent = program ? 'Local compilation' : live ? 'Read only · Ethereum' : 'Sample data · 31337'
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
    edited()
  } catch (err) { notice(err.message) }
}

let currentDoc = 'docs/README.md'
let docsURL = ''

function showPage(page) {
  for (const panel of document.querySelectorAll('body > main')) panel.hidden = panel.id !== page
  for (const link of document.querySelectorAll('header nav a')) {
    if (link.dataset.page === page) link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  }
  document.title = page === 'workspace' ? 'Cobra Script Runner' :
    (page === 'examples' ? 'Examples' : 'Documentation') + ' · Cobra'
}

function showDoc(page = currentDoc, section = '') {
  const content = $('docs-content')
  currentDoc = page
  $('docs-search').value = ''
  content.innerHTML = DOC_PAGES[page]
  for (const block of content.querySelectorAll('pre > code')) {
    const button = document.createElement('button')
    button.className = 'copy-block'
    button.textContent = 'Copy code'
    button.onclick = () => copy(block.textContent)
    const wrapper = document.createElement('div')
    wrapper.className = 'code-example'
    const pre = block.parentElement
    pre.replaceWith(wrapper)
    wrapper.append(button, pre)
  }
  const title = content.querySelector('h1')
  document.title = title.textContent + ' · Cobra'
  const name = page.match(/^examples\/(.+)\.cobra$/)?.[1]
  if (scripts.has(name)) {
    const open = document.createElement('a')
    open.className = 'open-script'
    open.href = '?script=' + name
    open.dataset.script = name
    open.textContent = 'Open in Script Runner →'
    title.after(open)
  }
  for (const heading of content.querySelectorAll('h2[id], h3[id]')) {
    const link = document.createElement('a')
    link.href = documentPath(page, heading.id)
    link.dataset.doc = page
    link.dataset.section = heading.id
    link.className = 'anchor'
    link.setAttribute('aria-label', 'Link to ' + heading.textContent)
    link.textContent = '#'
    heading.append(link)
  }
  for (const link of document.querySelectorAll('.docs-menu a')) {
    const current = link.dataset.doc === (name ? 'docs/examples.md' : page)
    if (current) link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  }
  $('reader').scrollTop = 0
  if (section) content.querySelector('[id="' + CSS.escape(section) + '"]')?.scrollIntoView()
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
  $('reader').scrollTop = 0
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
function navigate() {
  const url = pageURL(location.href)
  const doc = url.searchParams.get('doc')
  if (doc && Object.hasOwn(DOC_PAGES, doc)) {
    showPage('documentation')
    const path = url.search + url.hash
    if (docsURL !== path) {
      let section = ''
      try { section = decodeURIComponent(url.hash.slice(1)) } catch { /* Ignore malformed anchors. */ }
      showDoc(doc, section)
    }
    docsURL = path
    document.title = $('docs-content').querySelector('h1').textContent + ' · Cobra'
    $('docs-link').href = path
  } else if (url.searchParams.has('examples')) {
    showPage('examples')
  } else {
    showPage('workspace')
    const name = url.searchParams.get('script')
    const next = scripts.has(name) ? name : url.hash.startsWith('#cobra=') ? 'scratch' : initial[0].name
    if (next !== active.name) select(next)
    const runnerURL = url.search + url.hash || '?'
    $('runner-link').href = runnerURL
    document.querySelector('.brand').href = runnerURL
  }
}

window.addEventListener('popstate', navigate)
document.addEventListener('click', event => {
  if (!event.target.closest('.actions summary')) document.querySelector('.actions').open = false
  const link = event.target.closest('[data-doc], [data-script], [data-page]')
  if (!link || event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  if (link.dataset.doc) {
    docsURL = '' // A search result may point to the already open section.
    visitPage(documentPath(link.dataset.doc, link.dataset.section))
  } else {
    const target = link.dataset.page === 'workspace' ? $('runner-link') : link
    visitPage(target.getAttribute('href'))
  }
  navigate()
})
for (const button of document.querySelectorAll('[data-open]')) {
  button.onclick = () => $(button.dataset.open).showModal()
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
$('download-plan').onclick = () => download(result.output, '.' + active.format + '.json')
$('copy-result').onclick = () => copy($('bytecode').hidden ? (result.error?.message ?? result.output) : $('hex').textContent)

function currentLink() {
  const live = settings.mode !== 'local' && active.format !== 'program'
  return shareURL(location.href, { source: active.source, args: active.args,
    format: active.format,
    mode: live ? 'live' : 'local', from: live ? settings.from : '', block: live ? settings.block : '' })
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
  if (settings.mode !== 'local' && active.format !== 'program') {
    $('live-block').textContent = response?.blockNumber == null ? (settings.block || 'Latest')
      : '#' + format(response.blockNumber)
    $('live-hash').textContent = response?.blockHash || 'Run a script to select a block.'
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
  $('plan').hidden = !response?.plan
  $('guidance').textContent = guidance(state)
  if (active.format === 'program' && state === 'success') {
    $('value').classList.remove('empty')
    $('value').textContent = response.output
  } else if (response?.plan) {
    $('value').classList.remove('empty')
    $('value').textContent = response.output
    $('plan-note').textContent = (settings.mode === 'local' ? 'Local simulation · chain 31337. ' : 'Ethereum mainnet. ')
      + (active.format === 'transaction' ? 'Unsigned request. ' : 'Proposed call. ')
      + 'Nothing was sent. Verify the target, value and calldata before use.'
  } else if (state === 'success') render(response.output)
  else {
    $('value').classList.remove('empty')
    $('value').textContent = error?.message || ''
  }
  tab(false)
}

function guidance(state) {
  if (active.format === 'program') {
    if (state === 'success') {
      return 'Calldata for CobraExecutor.execute. Verify the program and simulate it from the owner account before signing.'
    }
    if (state !== 'ready') return ''
    const intro = active.original.format === 'program' ? active.hint + ' ' : ''
    return intro + 'Compilation is local. Execution requires a call from the executor owner.'
  }
  if (state !== 'ready') return ''
  if (settings.mode === 'local') return 'Local EVM · fixed sample data.'
  const provider = { public: 'PublicNode', custom: 'your RPC', wallet: 'your wallet RPC' }[settings.mode]
  return (active.hint && active.network === 'live' ? active.hint + ' ' : '')
    + 'The script and arguments are sent to ' + provider + '.'
}

function stop() {
  clearTimeout(timer)
  job?.terminate?.()
  job?.abort?.()
  job = null
  $('run').querySelector('span').textContent = active.format === 'program' ? 'Compile' : 'Run'
  $('run').classList.remove('busy')
}

function execute(scroll) {
  stop()
  code.mark()
  if (!active.source.trim()) {
    display(null, 'ready', 'Enter a script to run')
    return
  }
  const program = active.format === 'program'
  display(null, 'running', program ? 'Compiling…' : settings.mode === 'local' ? 'Running local EVM…' : 'Reading Ethereum…')
  $('run').querySelector('span').textContent = 'Stop'
  $('run').classList.add('busy')
  if (scroll && matchMedia('(max-width:840px)').matches) {
    document.querySelector('aside').scrollIntoView({ block: 'start' })
  }
  function finish(response) {
    stop()
    const error = response.error
    if (error?.line) code.mark(error.line)
    if (error) {
      display(response, 'error', error.code ? 'Cobra error ' + error.code : 'Could not run')
    } else {
      const label = program ? 'Compiled · ' + format((response.output.length - 2) / 2) + ' bytes' : 'Success'
      display(response, 'success', label)
    }
  }
  try {
    if (program && active.inputs?.length && active.source === active.original.source &&
        argumentsFor(active.args).length !== active.inputs.length) {
      showInputs(true)
      throw Error('This example expects ' + active.inputs.length + ' arguments. See the list under Arguments.')
    }
    if (program || settings.mode === 'local') {
      const worker = job = new Worker(workerURL)
      worker.onmessage = e => { if (worker === job) finish(e.data) }
      worker.onerror = () => {
        if (worker === job) finish({ error: { message: 'Could not start the local EVM worker.' } })
      }
      timer = setTimeout(() => finish({ error: { message: 'Run stopped after 15 seconds.' } }), 15000)
      worker.postMessage({ contracts: CONTRACTS, source: active.source, args: active.args, format: active.format })
    } else {
      const controller = job = new AbortController()
      const options = { format: active.format, rpc: settings.mode === 'custom' ? settings.rpc : DEFAULT_RPC,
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
  const dirty = active.source !== active.original.source || active.args !== active.original.args ||
    active.format !== active.original.format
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
  // Keep each script's data source with its edits. A local script must not
  // silently switch to a public RPC after browsing another example.
  if (!preserveMode && active && active.name !== name) active.connection = { ...settings }
  active = scripts.get(name)
  if (!preserveMode) {
    const mode = active.network === 'live' || active.format === 'program' ? 'public' : 'local'
    Object.assign(settings, active.connection || { mode, from: '', block: '' })
  }
  updateMode()
  $('filename').textContent = name + '.cobra'
  code.load(active.source)
  $('args').value = active.args
  $('result-format').value = active.format
  showHint()
  showInputs(Boolean(active.args || active.inputs?.length || active.source.includes('msg.args')))
  update()
  stop()
  display(null, 'ready', active.format === 'program' ? 'Ready to compile' : 'Ready to run')
  $('workspace').scrollTop = 0
}

function showHint() {
  let hint = active.hint || 'Optional. Pass up to 64 comma-separated integers or addresses.'
  if (active.format === 'program') {
    hint = active.inputs?.length ? 'In order, enter ' + active.inputs.join(', ') + '.' : 'Optional signed integers or addresses.'
  } else if (active.format !== 'read') {
    hint = 'End with (to, value_wei, calldata). ' + (active.hint || 'Calldata must be binary bytes.')
  }
  $('hint').textContent = hint
}

function showInputs(open) {
  $('inputs').hidden = !open
  $('toggle-args').setAttribute('aria-expanded', String(open))
}
$('toggle-args').onclick = () => showInputs($('inputs').hidden)
$('result-format').onchange = () => {
  active.format = $('result-format').value
  updateMode()
  showHint()
  edited()
}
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
  select(active.name, true)
}
$('run').onclick = toggle
document.addEventListener('keydown', event => {
  if (document.querySelector('dialog[open]')) return
  if (event.key === 'Escape') document.querySelector('.actions').open = false
  if ($('workspace').hidden) return
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.repeat) {
    event.preventDefault()
    toggle()
  }
}, true)
select(initial[0].name)
try {
  const shared = readShare(location.hash)
  const params = pageURL(location.href).searchParams
  if (shared && !['doc', 'examples', 'script'].some(key => params.has(key))) {
    Object.assign(scripts.get('scratch'), { source: shared.source, args: shared.args, format: shared.format || 'read' })
    Object.assign(settings, { mode: shared.mode === 'live' ? 'public' : 'local',
      from: shared.from, block: shared.block })
    select('scratch', true)
    execute(false)
  }
} catch (err) { notice(err.message) }
navigate()
