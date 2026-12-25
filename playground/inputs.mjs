export function argumentsFor(text) {
  if (!text.trim()) return []
  const parts = text.trim().split(/(?:\s*,\s*|\s+)/)
  if (parts.length > 64) throw Error('Supply at most 64 arguments.')
  return parts.map((s, i) => {
    if (s.length > 100 || !/^(?:-?[0-9]+|0x[0-9a-f]+)$/i.test(s)) {
      throw Error('Argument ' + (i + 1) + ' must be a decimal integer or 0x address.')
    }
    const n = BigInt(s)
    if (BigInt.asIntN(256, n) !== n) throw Error('Argument ' + (i + 1) + ' exceeds int256.')
    return n
  })
}
