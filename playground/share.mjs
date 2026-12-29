const encoder = new TextEncoder()
const decoder = new TextDecoder('utf-8', { fatal: true })
export const HOSTED_RUNNER = 'https://g-r-a-n-t.github.io/cobra/'

function base64url(bytes) {
  let binary = ''
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return btoa(binary).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '')
}

function unbase64url(text) {
  if (!/^[A-Za-z0-9_-]+$/.test(text) || text.length > 16000) throw Error('Invalid share link.')
  const binary = atob(text.replaceAll('-', '+').replaceAll('_', '/')
    + '='.repeat((4 - text.length % 4) % 4))
  return Uint8Array.from(binary, c => c.charCodeAt(0))
}

export function shareURL(base, { source, args = '', mode = 'local', from = '', block = '', format = 'read' }) {
  if (!['read', 'call', 'transaction', 'program'].includes(format)) throw Error('Invalid result format.')
  if (encoder.encode(source).length > 4096 || args.length > 6600 ||
      !['local', 'live'].includes(mode) || from.length > 42 || block.length > 20) {
    throw Error('This script or its settings are too large to share.')
  }
  const payload = { v: 1, source, args, mode, from, block }
  if (format !== 'read') payload.format = format
  const baseURL = new URL(base)
  const url = baseURL.protocol === 'https:' ? baseURL : new URL(HOSTED_RUNNER)
  url.searchParams.delete('doc')
  url.searchParams.delete('examples')
  url.searchParams.delete('script')
  url.hash = 'cobra=' + base64url(encoder.encode(JSON.stringify(payload)))
  return url.href
}

export function readShare(hash) {
  if (!hash.startsWith('#cobra=')) return null
  let payload
  try { payload = JSON.parse(decoder.decode(unbase64url(hash.slice(7)))) }
  catch { throw Error('Invalid share link.') }
  if (payload?.v !== 1 || typeof payload.source !== 'string' ||
      (payload.format !== undefined && !['read', 'call', 'transaction', 'program'].includes(payload.format)) ||
      typeof payload.args !== 'string' || !['local', 'live'].includes(payload.mode) ||
      typeof payload.from !== 'string' || typeof payload.block !== 'string' ||
      encoder.encode(payload.source).length > 4096 || payload.args.length > 6600 ||
      payload.from.length > 42 || payload.block.length > 20) {
    throw Error('Invalid or unsupported share link.')
  }
  return payload
}
