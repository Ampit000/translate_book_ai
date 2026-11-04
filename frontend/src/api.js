const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

async function request(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, options)
  if (!response.ok) {
    let message = 'Не удалось связаться с сервером.'
    try {
      const body = await response.json()
      message = body.detail || message
    } catch {
      // Keep the readable fallback when the server did not return JSON.
    }
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return response.json()
}

export function createJob(file, validate) {
  const form = new FormData()
  form.append('file', file)
  form.append('validate', String(validate))
  return request('/api/jobs', { method: 'POST', body: form })
}

export function getJob(jobId) {
  return request(`/api/jobs/${encodeURIComponent(jobId)}`)
}

export function getHealth() {
  return request('/api/health')
}

export function downloadUrl(path) {
  return `${apiBase}${path}`
}
