const API_URL = 'http://localhost:8000'

// An error the screens can show: the API's own code, message and correlation ID
export class ApiError extends Error {
  constructor(status, code, message, correlationId) {
    super(message)
    this.status = status
    this.code = code
    this.correlationId = correlationId
  }
}

// Every call to the backend goes through here
export async function apiCall(path, { method = 'GET', body, token } = {}) {
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  if (token) headers['Authorization'] = `Bearer ${token}`

  let response
  try {
    response = await fetch(API_URL + path, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    // fetch only throws when no reply came back at all (e.g. the API isn't running)
    throw new ApiError(0, 'DEPENDENCY_UNAVAILABLE', 'The portal could not reach the API.')
  }

  const data = await response.json().catch(() => null)   // null if the reply isn't JSON
  if (!response.ok) {
    const error = data?.error
    throw new ApiError(
      response.status,
      error?.code ?? 'UNKNOWN',
      error?.message ?? 'Something went wrong.',
      error?.correlation_id,
    )
  }
  return data
}

// Log in: get a token, then ask the server who it belongs to
export async function login(userId) {
  const { access_token: token } = await apiCall('/auth/token', {
    method: 'POST',
    body: { user_id: userId },
  })
  const me = await apiCall('/auth/me', { token })
  return { userId: me.user_id, role: me.role, token }
}