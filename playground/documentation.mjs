import { readFileSync, readdirSync } from 'node:fs'
import { posix } from 'node:path'
import { Marked } from 'marked'

const read = path => readFileSync('../' + path, 'utf8')
const escape = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;')
const menu = [
  ['Overview', 'docs/README.md'], ['Start here', 'docs/quickstart.md'],
  ['Execution modes', 'docs/modes.md'], ['Language', 'docs/language.md'],
  ['Ethereum', 'docs/ethereum.md'], ['DeFi', 'docs/defi.md'],
  ['Examples', 'docs/examples.md'], ['Playground', 'docs/playground.md'],
  ['RPC', 'docs/rpc.md'], ['Contracts', 'docs/contracts.md'],
  ['Raw calls', 'docs/raw-calls.md'], ['Errors and limits', 'docs/errors.md'],
  ['Gas usage', 'docs/gas.md'], ['Development', 'docs/development.md'],
]
const docs = new Set(menu.map(([, path]) => path))
const examples = readdirSync('../examples').filter(name => name.endsWith('.cobra'))
const sources = new Set(examples.map(name => 'examples/' + name))

function pageHtml(path) {
  const headings = new Set()
  const marked = new Marked({ renderer: {
    html(token) { return escape(token.text) },
    heading(token) {
      const slug = token.text.toLowerCase().replace(/[^\p{L}\p{N}_ -]/gu, '').replaceAll(' ', '-')
      if (headings.has(slug)) throw Error('Duplicate documentation heading: ' + path + '#' + slug)
      headings.add(slug)
      return '<h' + token.depth + ' id="' + escape(slug) + '">' + this.parser.parseInline(token.tokens)
        + '</h' + token.depth + '>\n'
    },
    link(token) {
      const label = this.parser.parseInline(token.tokens)
      const href = token.href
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
  for (const path of sources) {
    const title = path.split('/').at(-1)
    pages[path] = '<h1>' + escape(title) + '</h1><p>Example source</p><pre><code>'
      + escape(read(path)) + '</code></pre>'
  }
  return { menu, pages }
}
