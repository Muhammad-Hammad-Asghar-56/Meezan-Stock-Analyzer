export async function api(path, method = 'GET', body, signal) {
  const response = await fetch('/api/' + path, {
    method, signal, credentials: 'same-origin', cache: 'no-store',
    headers: method === 'GET' ? {} : {
      'Content-Type': 'application/json',
      'X-Fundscope-Request': '1',
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    const error = new Error(typeof data?.detail === 'string' ? data.detail : 'Could not complete the request. Try again.')
    error.status = response.status
    throw error
  }
  return data
}

export function accountHref(path, fund, investments = false) {
  const params = new URLSearchParams()
  if (fund) params.set('fund', fund)
  if (investments && path !== '/') params.set('view', 'investments')
  const query = params.size ? '?' + params.toString() : ''
  return path + query + (investments && path === '/' ? '#investments' : '')
}
