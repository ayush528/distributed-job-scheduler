import { useState, useEffect } from 'react'
import api from '../api'

function Badge({ status }) {
  return <span className={`badge badge-${status}`}>{status}</span>
}

function Modal({ title, onClose, children }) {
  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal">
        <div className="modal-header">
          <h3>{title}</h3>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}

const JOB_TYPES = ['immediate', 'delayed', 'cron']

export default function JobsPage({ selectedQueue }) {
  const [jobs, setJobs] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [creating, setCreating] = useState(false)
  const [selectedJob, setSelectedJob] = useState(null)
  const [filter, setFilter] = useState('')
  const [offset, setOffset] = useState(0)
  const LIMIT = 15
  const [form, setForm] = useState({ name: '', job_type: 'immediate', priority: 50, cron_expression: '', scheduled_at: '', payload_type: 'noop', url: '', method: 'GET', command: '' })
  const [error, setError] = useState('')

  async function load(off = 0, st = filter) {
    if (!selectedQueue) return
    setLoading(true)
    const params = `?limit=${LIMIT}&offset=${off}` + (st ? `&status=${st}` : '')
    try {
      const d = await api.listJobs(selectedQueue.id, params)
      setJobs(d.items || [])
      setTotal(d.total || 0)
      setOffset(off)
    } finally { setLoading(false) }
  }

  useEffect(() => { load() }, [selectedQueue])

  async function createJob(e) {
    e.preventDefault(); setError('')
    const payload = form.payload_type === 'noop' ? { type: 'noop' }
      : form.payload_type === 'http_request' ? { type: 'http_request', method: form.method, url: form.url }
      : { type: 'shell_command', command: form.command }

    const body = {
      name: form.name,
      job_type: form.job_type,
      priority: parseInt(form.priority),
      payload,
    }
    if (form.job_type === 'cron') body.cron_expression = form.cron_expression
    if (form.job_type === 'delayed') body.scheduled_at = form.scheduled_at

    try {
      const j = await api.createJob(selectedQueue.id, body)
      setJobs(prev => [j, ...prev])
      setTotal(t => t + 1)
      setCreating(false)
    } catch (err) { setError(err.message || 'Failed to create job') }
  }

  async function cancel(id) {
    try {
      const updated = await api.cancelJob(id)
      setJobs(prev => prev.map(j => j.id === id ? updated : j))
    } catch (err) { alert(err.message) }
  }

  const set = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }))
  const fmt = (dt) => dt ? new Date(dt).toLocaleString() : '—'
  const canCancel = (s) => ['pending', 'running'].includes(s)

  if (!selectedQueue) return (
    <div className="card">
      <div className="empty-state">
        <div className="empty-icon">📋</div>
        <p>Select a queue from the Queues page to manage its jobs.</p>
      </div>
    </div>
  )

  return (
    <div>
      <div className="topbar">
        <div className="page-header" style={{ margin: 0 }}>
          <h2>Jobs — {selectedQueue.name}</h2>
          <p>{total} total jobs</p>
        </div>
        <div style={{ display: 'flex', gap: '.75rem', alignItems: 'center' }}>
          <select id="status-filter" className="form-select" style={{ width: 140 }} value={filter} onChange={e => { setFilter(e.target.value); load(0, e.target.value) }}>
            <option value="">All statuses</option>
            {['pending','running','completed','failed','dead','cancelled'].map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <button id="create-job-btn" className="btn btn-primary" onClick={() => setCreating(true)}>+ New Job</button>
        </div>
      </div>

      <div className="card">
        {loading ? <div className="loading-center"><span className="spinner" /></div> : (
          jobs.length === 0 ? (
            <div className="empty-state"><div className="empty-icon">📭</div><p>No jobs found.</p></div>
          ) : (
            <>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Name</th><th>Type</th><th>Status</th><th>Priority</th><th>Created</th><th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {jobs.map(j => (
                      <tr key={j.id}>
                        <td>
                          <div style={{ fontWeight: 600 }}>{j.name}</div>
                          <div className="td-mono">{j.id}</div>
                        </td>
                        <td><Badge status={j.job_type} /></td>
                        <td><Badge status={j.status} /></td>
                        <td>{j.priority}</td>
                        <td style={{ color: 'var(--text-muted)', fontSize: '.8rem' }}>{fmt(j.created_at)}</td>
                        <td>
                          <div style={{ display: 'flex', gap: '.4rem' }}>
                            <button className="btn btn-ghost btn-sm" onClick={() => setSelectedJob(j)}>Detail</button>
                            {canCancel(j.status) && <button className="btn btn-danger btn-sm" onClick={() => cancel(j.id)}>Cancel</button>}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="pagination">
                <div className="pagination-info">Showing {offset + 1}–{Math.min(offset + LIMIT, total)} of {total}</div>
                <div className="pagination-btns">
                  <button className="btn btn-ghost btn-sm" disabled={offset === 0} onClick={() => load(offset - LIMIT)}>← Prev</button>
                  <button className="btn btn-ghost btn-sm" disabled={offset + LIMIT >= total} onClick={() => load(offset + LIMIT)}>Next →</button>
                </div>
              </div>
            </>
          )
        )}
      </div>

      {creating && (
        <Modal title="New Job" onClose={() => setCreating(false)}>
          {error && <div className="auth-error">{error}</div>}
          <form onSubmit={createJob}>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Job Name *</label>
                <input id="job-name" className="form-input" value={form.name} onChange={set('name')} required /></div>
              <div className="form-group"><label className="form-label">Type *</label>
                <select id="job-type" className="form-select" value={form.job_type} onChange={set('job_type')}>
                  {JOB_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
                </select></div>
            </div>
            {form.job_type === 'cron' && (
              <div className="form-group"><label className="form-label">Cron Expression *</label>
                <input id="cron-expr" className="form-input" placeholder="0 9 * * 1-5" value={form.cron_expression} onChange={set('cron_expression')} required /></div>
            )}
            {form.job_type === 'delayed' && (
              <div className="form-group"><label className="form-label">Scheduled At *</label>
                <input id="scheduled-at" type="datetime-local" className="form-input" value={form.scheduled_at} onChange={set('scheduled_at')} required /></div>
            )}
            <div className="form-group"><label className="form-label">Priority (0-100)</label>
              <input id="job-priority" type="number" min="0" max="100" className="form-input" value={form.priority} onChange={set('priority')} /></div>
            <div className="form-group"><label className="form-label">Payload Type</label>
              <select id="payload-type" className="form-select" value={form.payload_type} onChange={set('payload_type')}>
                <option value="noop">noop (test)</option>
                <option value="http_request">http_request</option>
                <option value="shell_command">shell_command</option>
              </select></div>
            {form.payload_type === 'http_request' && (
              <div className="form-row">
                <div className="form-group"><label className="form-label">Method</label>
                  <select id="http-method" className="form-select" value={form.method} onChange={set('method')}>
                    {['GET','POST','PUT','PATCH','DELETE'].map(m => <option key={m}>{m}</option>)}
                  </select></div>
                <div className="form-group"><label className="form-label">URL *</label>
                  <input id="http-url" className="form-input" placeholder="https://..." value={form.url} onChange={set('url')} required /></div>
              </div>
            )}
            {form.payload_type === 'shell_command' && (
              <div className="form-group"><label className="form-label">Command *</label>
                <input id="shell-cmd" className="form-input" placeholder="echo hello" value={form.command} onChange={set('command')} required /></div>
            )}
            <div className="form-actions">
              <button id="create-job-submit" type="submit" className="btn btn-primary">Create Job</button>
              <button type="button" className="btn btn-ghost" onClick={() => setCreating(false)}>Cancel</button>
            </div>
          </form>
        </Modal>
      )}

      {selectedJob && (
        <Modal title="Job Detail" onClose={() => setSelectedJob(null)}>
          <div style={{ display: 'grid', gap: '.5rem', fontSize: '.875rem' }}>
            {[['ID', selectedJob.id], ['Name', selectedJob.name], ['Type', selectedJob.job_type], ['Status', selectedJob.status], ['Priority', selectedJob.priority], ['Cron', selectedJob.cron_expression || '—'], ['Scheduled At', fmt(selectedJob.scheduled_at)], ['Created', fmt(selectedJob.created_at)]].map(([k, v]) => (
              <div key={k} style={{ display: 'flex', gap: '1rem', borderBottom: '1px solid var(--border)', paddingBottom: '.4rem' }}>
                <span style={{ color: 'var(--text-muted)', minWidth: 100 }}>{k}</span>
                <span style={{ color: 'var(--text-primary)', fontFamily: k === 'ID' ? 'monospace' : 'inherit', fontSize: k === 'ID' ? '.75rem' : 'inherit' }}>{v}</span>
              </div>
            ))}
            {selectedJob.payload && (
              <div>
                <div style={{ color: 'var(--text-muted)', marginBottom: '.25rem' }}>Payload</div>
                <pre style={{ background: 'var(--bg-surface)', padding: '.75rem', borderRadius: 'var(--radius-sm)', fontSize: '.78rem', overflow: 'auto', color: 'var(--text-secondary)' }}>
                  {JSON.stringify(selectedJob.payload, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </Modal>
      )}
    </div>
  )
}
