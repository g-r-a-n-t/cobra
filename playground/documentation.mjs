import { readFileSync, readdirSync } from 'node:fs'
import { posix } from 'node:path'
import { Marked } from 'marked'

const read = path => readFileSync('../' + path, 'utf8')
const escape = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;')
const menu = [
  ['Overview', 'docs/README.md'], ['Quickstart', 'docs/quickstart.md'],
  ['Script Runner', 'docs/playground.md'], ['Execution modes', 'docs/modes.md'],
  ['Programmable transactions', 'docs/transactions.md'], ['Language', 'docs/language.md'],
  ['Ethereum', 'docs/ethereum.md'], ['DeFi', 'docs/defi.md'],
  ['Example index', 'docs/examples.md'],
  ['RPC', 'docs/rpc.md'], ['Contracts', 'docs/contracts.md'],
  ['Raw calls', 'docs/raw-calls.md'], ['Errors and limits', 'docs/errors.md'],
  ['Gas usage', 'docs/gas.md'], ['Development', 'docs/development.md'],
]
const docs = new Set(menu.map(([, path]) => path))
const examples = readdirSync('../examples').filter(name => name.endsWith('.cobra'))
const sources = new Set(examples.map(name => 'examples/' + name))
const slug = title => title.toLowerCase().replace(/[^\p{L}\p{N}_ -]/gu, '').replaceAll(' ', '-')

function plain(text) {
  return text.replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/[`*#|]/g, ' ')
    .replace(/\s+/g, ' ').trim()
}

function sections(path, pageTitle) {
  const entries = []
  let title = pageTitle
  let section = ''
  let lines = []
  let fenced = false
  const finish = () => {
    const text = plain(lines.join(' '))
    if (text.length > 20 || section) entries.push({ path, pageTitle, title, section, text })
  }
  for (const line of read(path).split('\n')) {
    if (/^\s*(```|~~~)/.test(line)) {
      fenced = !fenced
      continue
    }
    const heading = !fenced && line.match(/^#{1,6} (.+)$/)
    if (heading) {
      finish()
      title = plain(heading[1])
      section = slug(heading[1])
      lines = []
    } else lines.push(line)
  }
  finish()
  return entries
}

function pageHtml(path) {
  const headings = new Set()
  const marked = new Marked({ renderer: {
    html(token) { return escape(token.text) },
    heading(token) {
      const anchor = slug(token.text)
      if (headings.has(anchor)) throw Error('Duplicate documentation heading: ' + path + '#' + anchor)
      headings.add(anchor)
      return '<h' + token.depth + ' id="' + escape(anchor) + '">' + this.parser.parseInline(token.tokens)
        + '</h' + token.depth + '>\n'
    },
    link(token) {
      const label = this.parser.parseInline(token.tokens)
      const href = token.href
      if (href === 'https://g-r-a-n-t.github.io/cobra/') {
        return '<a href="?" data-page="workspace">' + label + '</a>'
      }
      if (/^https?:\/\//.test(href)) return '<a href="' + escape(href)
        + '" target="_blank" rel="noopener noreferrer">' + label + '</a>'
      const [target, fragment = ''] = href.split('#', 2)
      let destination = target ? posix.normalize(posix.join(posix.dirname(path), target)) : path
      if (destination === 'README.md') destination = 'docs/README.md'
      if (docs.has(destination) || sources.has(destination)) {
        return '<a href="?doc=' + encodeURIComponent(destination) + (fragment ? '#' + encodeURIComponent(fragment) : '')
          + '" data-doc="' + escape(destination) + '" data-section="' + escape(fragment) + '">' + label + '</a>'
      }
      return '<a href="https://github.com/g-r-a-n-t/cobra/blob/main/' + escape(destination)
        + '" target="_blank" rel="noopener noreferrer">' + label + '</a>'
    },
  } })
  return marked.parse(read(path))
}

export function documentation() {
  const pages = Object.fromEntries(menu.map(([, path]) => [path, pageHtml(path)]))
  const index = menu.flatMap(([pageTitle, path]) => sections(path, pageTitle))
  for (const path of sources) {
    const title = path.split('/').at(-1)
    pages[path] = '<h1>' + escape(title) + '</h1><p>Example source</p><pre><code>'
      + escape(read(path)) + '</code></pre>'
    index.push({ path, pageTitle: 'Example source', title, section: '',
      text: plain(read(path)) })
  }
  return { menu, pages, index }
}
