export function isBuilder(format = 'read') {
  if (!['read', 'call', 'transaction'].includes(format)) throw Error('Unknown result format.')
  return format !== 'read'
}

// Decode (address,uint256,bytes) without passing any integer through Number
// until its bounds have been checked. Accept only canonical ABI padding.
export function formatPlan(raw, format, chainId) {
  const invalid = () => { throw Error('Invalid Cobra call plan.') }
  if (!isBuilder(format) || typeof raw !== 'string' || raw.length < 258 || raw.length > 2306 ||
      !/^0x[0-9a-f]+$/i.test(raw)) invalid()
  const word = i => BigInt('0x' + raw.slice(2 + 64 * i, 66 + 64 * i))
  const target = word(0), value = word(1), size = word(3)
  if (!target || target >= 1n << 160n || value >= 1n << 255n || word(2) !== 96n || size > 1024n ||
      raw.length !== 258 + Math.ceil(Number(size) / 32) * 64) invalid()
  const end = 258 + Number(size) * 2
  if (/[^0]/.test(raw.slice(end))) invalid()
  const call = { to: '0x' + target.toString(16).padStart(40, '0'),
    value: '0x' + value.toString(16), data: '0x' + raw.slice(258, end) }
  const request = format === 'transaction' ? { chainId: '0x' + BigInt(chainId).toString(16), ...call } : call
  return { output: JSON.stringify(request, null, 2), plan: request }
}
