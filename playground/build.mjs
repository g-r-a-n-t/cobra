import { readFileSync, writeFileSync, readdirSync } from 'node:fs'
import { build } from 'esbuild'
import { icons } from 'lucide'
import { contracts } from './contracts.mjs'
import { examples } from './examples.mjs'
import { documentation } from './documentation.mjs'

const read = path => readFileSync(path, 'utf8')
const url = (path, type) => 'data:' + type + ';base64,' + readFileSync(path).toString('base64')
const font = family => url('node_modules/@fontsource-variable/' + family + '/files/' + family + '-latin-wght-normal.woff2', 'font/woff2')
const escape = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const packages = new Set(['lucide', '@fontsource-variable/inter', '@fontsource-variable/jetbrains-mono'])

function icon(name) {
  const elements = icons[name].map(([tag, props]) => {
    const attrs = Object.entries(props).map(([k, v]) => k + '="' + v + '"').join(' ')
    return '<' + tag + ' ' + attrs + '/>'
  })
  return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">' + elements.join('') + '</svg>'
}

function button(item) {
  const description = item.hint || item.source.match(/^# (.+)/)?.[1] || item.name + '.cobra'
  return '<a class="example" href="?script=' + item.name + '" data-script="' + item.name + '">'
    + icon(item.icon) + '<span><strong>' + escape(item.title) + '</strong><small>'
    + escape(description) + '</small></span>' + icon('ArrowUpRight') + '</a>'
}

async function bundle(entry, values) {
  const define = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, JSON.stringify(v)]))
  const result = await build({
    entryPoints: [entry], platform: 'browser', target: 'es2022', format: 'iife',
    bundle: true, minify: true, write: false, metafile: true, define,
  })
  for (const path of Object.keys(result.metafile.inputs)) {
    const name = path.match(/^node_modules\/((?:@[^/]+\/)?[^/]+)\//)
    if (name) packages.add(name[1])
  }
  return result.outputFiles[0].text
}

const worker = await bundle('worker.mjs', {})
const { menu: docMenu, pages: docPages, index: docIndex } = documentation()
const script = await bundle('app.mjs', { WORKER_SOURCE: worker, EXAMPLES: examples,
  CONTRACTS: contracts, DOC_PAGES: docPages, DOC_INDEX: docIndex })
const lock = JSON.parse(read('package-lock.json'))
const licenses = ['Cobra\nhttps://github.com/g-r-a-n-t/cobra\n' + read('../LICENSE')]
for (const name of [...packages].sort()) {
  const folder = 'node_modules/' + name + '/'
  const file = readdirSync(folder).find(s => /^license(\.md|\.txt)?$/i.test(s))
  if (!file) throw Error('Missing license for ' + name)
  const entry = lock.packages['node_modules/' + name]
  licenses.push(name + ' ' + entry.version + '\n' + entry.resolved + '\n' + read(folder + file))
}

const fields = {
  favicon: url('../assets/favicon.svg', 'image/svg+xml'),
  logo: url('../assets/cobra-dark.svg', 'image/svg+xml'),
  styles: read('style.css').replace('{{inter}}', font('inter')).replace('{{mono}}', font('jetbrains-mono')),
  program: examples.filter(item => item.format === 'program').map(button).join(''),
  live: examples.filter(item => item.network === 'live').map(button).join(''),
  read: examples.filter(item => item.network !== 'live' && item.section === 'read').map(button).join(''),
  markets: examples.filter(item => item.network !== 'live' && item.section === 'markets').map(button).join(''),
  language: examples.filter(item => item.network !== 'live' && item.section === 'language').map(button).join(''),
  docmenu: docMenu.map(([title, path]) => '<a href="?doc=' + encodeURIComponent(path) + '" data-doc="' + path + '">' + escape(title) + '</a>').join(''),
  licenses: escape(licenses.join('\n\n')),
  script: script.replace(/<\/script/gi, '<\\/script'),
}
const page = read('index.html').replace(/\{\{(\w+)\}\}/g, (_, name) => fields[name] ?? icon(name))
writeFileSync('../out/cobra-script-runner.html', page)
// Keep the original local path working for bookmarked builds.
writeFileSync('../out/cobra-playground.html', page)
console.log('Wrote out/cobra-script-runner.html (' + Buffer.byteLength(page) + ' bytes)')
