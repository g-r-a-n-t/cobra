import { editor } from './editor.mjs'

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

function notice(text) {
  $('notice').textContent = text
  $('notice').hidden = false
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { $('notice').hidden = true }, 2200)
}

function menu(open) {
  $('workspace').classList.toggle('open', open)
  $('menu').setAttribute('aria-expanded', String(open))
  if (open) $('close-menu').focus()
}
$('menu').onclick = () => menu(true)
$('scrim').onclick = $('close-menu').onclick = () => menu(false)
for (const button of document.querySelectorAll('[data-open]')) {
  button.onclick = () => $(button.dataset.open).showModal()
}
if (/Mac|iPhone|iPad/.test(navigator.platform)) $('run').querySelector('kbd').textContent = '⌘ ↵'

async function copy(text) {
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
  notice('Copied to clipboard')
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
  job?.terminate()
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
  display(null, 'running', 'Running…')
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
    const worker = job = new Worker(workerURL)
    worker.onmessage = e => { if (worker === job) finish(e.data) }
    worker.onerror = () => {
      if (worker === job) finish({ error: { message: 'Could not start the local EVM worker.' } })
    }
    timer = setTimeout(() => finish({ error: { message: 'Run stopped after 15 seconds.' } }), 15000)
    worker.postMessage({ source: active.source, args: active.args })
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

function select(name) {
  menu(false)
  active = scripts.get(name)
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
select(initial[0].name)
