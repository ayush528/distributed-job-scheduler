const BASE = '/api/v1'

let _token = localStorage.getItem('token') || ''

export const setToken = (t) => { _token = t; localStorage.setItem('token', t) }
export const clearToken = () => { _token = ''; localStorage.removeItem('token') }
export const getToken = () => _token

async function req(method, path, body) {
  const headers = { 'Content-Type': 'application/json' }
  if (_token) headers['Authorization'] = `Bearer ${_token}`
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (res.status === 204) return null
  const data = await res.json()
  if (!res.ok) {
    let msg = data.message || data.error;
    if (Array.isArray(data.detail)) {
      msg = data.detail.map(d => `${d.loc[d.loc.length - 1]}: ${d.msg}`).join(', ');
    } else if (typeof data.detail === 'string') {
      msg = data.detail;
    }
    throw new Error(msg || 'Request failed');
  }
  return data
}

const api = {
  // Auth
  register: (b) => req('POST', '/auth/register', b),
  login: (b) => req('POST', '/auth/login', b),
  me: () => req('GET', '/auth/me'),

  // Organizations
  createOrg: (b) => req('POST', '/organizations', b),
  getOrg: (id) => req('GET', `/organizations/${id}`),
  updateOrg: (id, b) => req('PATCH', `/organizations/${id}`, b),
  deleteOrg: (id) => req('DELETE', `/organizations/${id}`),

  // Projects
  createProject: (orgId, b) => req('POST', `/organizations/${orgId}/projects`, b),
  listProjects: (orgId, p = '') => req('GET', `/organizations/${orgId}/projects${p}`),
  getProject: (id) => req('GET', `/projects/${id}`),
  deleteProject: (id) => req('DELETE', `/projects/${id}`),

  // Queues
  createQueue: (projId, b) => req('POST', `/projects/${projId}/queues`, b),
  listQueues: (projId, p = '') => req('GET', `/projects/${projId}/queues${p}`),
  getQueue: (id) => req('GET', `/queues/${id}`),
  pauseQueue: (id) => req('POST', `/queues/${id}/pause`),
  resumeQueue: (id) => req('POST', `/queues/${id}/resume`),

  // Retry policies
  upsertRetryPolicy: (qId, b) => req('PUT', `/queues/${qId}/retry-policy`, b),
  getRetryPolicy: (qId) => req('GET', `/queues/${qId}/retry-policy`),
  deleteRetryPolicy: (qId) => req('DELETE', `/queues/${qId}/retry-policy`),

  // Jobs
  createJob: (qId, b) => req('POST', `/queues/${qId}/jobs`, b),
  listJobs: (qId, p = '') => req('GET', `/queues/${qId}/jobs${p}`),
  getJob: (id) => req('GET', `/jobs/${id}`),
  cancelJob: (id) => req('POST', `/jobs/${id}/cancel`),
  listExecutions: (id) => req('GET', `/jobs/${id}/executions`),

  // DLQ
  listDLQ: (projId, p = '') => req('GET', `/projects/${projId}/dlq${p}`),
  requeueDLQ: (id) => req('POST', `/dlq/${id}/requeue`),

  // Logs
  listLogs: (execId, p = '') => req('GET', `/executions/${execId}/logs${p}`),

  // Metrics
  queueMetrics: (qId) => req('GET', `/metrics/queues/${qId}`),
  projectMetrics: (pId) => req('GET', `/metrics/projects/${pId}`),
  workerMetrics: () => req('GET', '/metrics/workers'),
}

export default api
