export async function authFetch(input: RequestInfo | URL, init: RequestInit = {}) {
  const token = localStorage.getItem('token')
  if (!token) {
    localStorage.removeItem('token')
    window.location.href = '/login'
    throw new Error('login_required')
  }

  const headers = new Headers(init.headers ?? {})
  headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(input, { ...init, headers })

  if (response.status === 401 || response.status === 403) {
    localStorage.removeItem('token')
    window.location.href = '/login'
  }

  return response
}
