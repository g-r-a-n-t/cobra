// Some browsers only allow fragment navigation on a file: URL. Keep the
// hosted query and its section together, e.g. #?doc=docs%2Fmodes.md#delegatecall.
export function pageURL(href) {
  const url = new URL(href)
  return url.protocol === 'file:' && url.hash.startsWith('#?') ? new URL(url.hash.slice(1), url) : url
}

export function visitPage(path) {
  if (location.protocol === 'file:') {
    location.hash = path.startsWith('?') ? '#' + path : path
  } else if (new URL(path, location.href).href !== location.href) {
    history.pushState(null, '', path)
  }
}

export function documentPath(page, section = '') {
  return '?doc=' + encodeURIComponent(page) + (section ? '#' + encodeURIComponent(section) : '')
}
