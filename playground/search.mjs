export function searchDocumentation(index, query, limit = 30) {
  const normalized = query.trim().toLocaleLowerCase()
  if (!normalized) return { total: 0, results: [] }
  const terms = normalized.split(/\s+/)
  const matches = []

  for (const entry of index) {
    const title = entry.title.toLocaleLowerCase()
    const pageTitle = entry.pageTitle.toLocaleLowerCase()
    const text = entry.text.toLocaleLowerCase()
    if (!terms.every(term => title.includes(term) || pageTitle.includes(term) || text.includes(term))) continue

    const hit = text.indexOf(terms.find(term => text.includes(term)) || '')
    const start = Math.max(0, hit - 65)
    const end = Math.min(entry.text.length, start + 190)
    const snippet = (start ? '…' : '') + entry.text.slice(start, end).trim()
      + (end < entry.text.length ? '…' : '')
    const score = (title.includes(normalized) ? 100 : 0)
      + (pageTitle.includes(normalized) ? 60 : 0)
      + (terms.every(term => title.includes(term)) ? 30 : 0)
      + (terms.every(term => pageTitle.includes(term)) ? 15 : 0)
    matches.push({ ...entry, snippet, score })
  }

  matches.sort((a, b) => b.score - a.score)
  return { total: matches.length, results: matches.slice(0, limit) }
}
