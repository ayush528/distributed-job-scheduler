import { useState, useEffect } from 'react'
import api from '../api'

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

export default function QueuesPage({ selectedOrg, onSelectQueue }) {
  const [projects, setProjects] = useState([])
  const [selectedProject, setSelectedProject] = useState(null)
  const [queues, setQueues] = useState([])
  const [metrics, setMetrics] = useState({})
  const [loadingProj, setLoadingProj] = useState(false)
  const [loadingQ, setLoadingQ] = useState(false)
  const [creatingProj, setCreatingProj] = useState(false)
  const [creatingQueue, setCreatingQueue] = useState(false)
  const [projForm, setProjForm] = useState({ name: '', slug: '' })
  const [queueForm, setQueueForm] = useState({ name: '', slug: '', concurrency_limit: 5, description: '' })
  const [error, setError] = useState('')

  useEffect(() => {
    if (!selectedOrg) return
    setLoadingProj(true)
    api.listProjects(selectedOrg.id)
      .then(d => setProjects(d.items || []))
      .catch(() => {})
      .finally(() => setLoadingProj(false))
  }, [selectedOrg])

  async function loadQueues(proj) {
    setSelectedProject(proj)
    setLoadingQ(true)
    try {
      const d = await api.listQueues(proj.id)
      const qs = d.items || []
      setQueues(qs)
      // Load metrics for each queue
      const m = {}
      await Promise.all(qs.map(q =>
        api.queueMetrics(q.id).then(data => { m[q.id] = data }).catch(() => {})
      ))
      setMetrics(m)
    } finally { setLoadingQ(false) }
  }

  async function createProject(e) {
    e.preventDefault(); setError('')
    try {
      const p = await api.createProject(selectedOrg.id, projForm)
      setProjects(prev => [...prev, p])
      setCreatingProj(false)
      setProjForm({ name: '', slug: '' })
    } catch (err) { setError(err.message || 'Failed') }
  }

  async function createQueue(e) {
    e.preventDefault(); setError('')
    try {
      const q = await api.createQueue(selectedProject.id, { ...queueForm, concurrency_limit: parseInt(queueForm.concurrency_limit) })
      setQueues(prev => [...prev, q])
      setCreatingQueue(false)
      setQueueForm({ name: '', slug: '', concurrency_limit: 5, description: '' })
    } catch (err) { setError(err.message || 'Failed') }
  }

  async function togglePause(q) {
    try {
      const updated = q.is_paused ? await api.resumeQueue(q.id) : await api.pauseQueue(q.id)
      setQueues(prev => prev.map(x => x.id === q.id ? updated : x))
    } catch (err) { alert(err.message) }
  }

  if (!selectedOrg) return (
    <div className="card">
      <div className="empty-state">
        <div className="empty-icon">👈</div>
        <p>Select an organization first from the Organizations page.</p>
      </div>
    </div>
  )

  return (
    <div>
      <div className="page-header">
        <h2>Queues</h2>
        <p>Org: <strong>{selectedOrg.name}</strong>{selectedProject ? ` → ${selectedProject.name}` : ''}</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '220px 1fr', gap: '1.25rem' }}>
        {/* Projects sidebar */}
        <div className="card" style={{ padding: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '.75rem' }}>
            <span style={{ fontSize: '.75rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.06em' }}>Projects</span>
            <button id="create-project-btn" className="btn btn-ghost btn-sm" onClick={() => setCreatingProj(true)}>+</button>
          </div>
          {loadingProj ? <div className="loading-center"><span className="spinner" /></div> : (
            projects.length === 0 ? <p style={{ color: 'var(--text-muted)', fontSize: '.8rem' }}>No projects yet</p> :
            projects.map(p => (
              <button key={p.id} className={`nav-item ${selectedProject?.id === p.id ? 'active' : ''}`}
                style={{ width: '100%', marginBottom: 2 }} onClick={() => loadQueues(p)}>
                📁 {p.name}
              </button>
            ))
          )}
        </div>

        {/* Queues main area */}
        <div>
          {!selectedProject ? (
            <div className="card">
              <div className="empty-state">
                <div className="empty-icon">📁</div>
                <p>Select a project to view its queues.</p>
              </div>
            </div>
          ) : (
            <>
              <div className="topbar">
                <div />
                <button id="create-queue-btn" className="btn btn-primary" onClick={() => setCreatingQueue(true)}>+ New Queue</button>
              </div>
              {loadingQ ? <div className="loading-center"><span className="spinner" /></div> :
                queues.length === 0 ? (
                  <div className="card">
                    <div className="empty-state"><div className="empty-icon">📭</div><p>No queues yet.</p></div>
                  </div>
                ) : (
                  <div style={{ display: 'grid', gap: '.75rem' }}>
                    {queues.map(q => {
                      const m = metrics[q.id] || {}
                      return (
                        <div key={q.id} className="card" style={{ cursor: 'pointer' }} onClick={() => onSelectQueue(q, selectedProject)}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '.5rem' }}>
                            <div>
                              <div style={{ fontWeight: 700 }}>{q.name}</div>
                              <div style={{ color: 'var(--text-muted)', fontSize: '.75rem', fontFamily: 'monospace' }}>{q.slug}</div>
                            </div>
                            <div style={{ display: 'flex', gap: '.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                              <span className={`badge ${q.is_paused ? 'badge-cancelled' : 'badge-completed'}`}>{q.is_paused ? 'paused' : 'active'}</span>
                              <button className={`btn btn-sm ${q.is_paused ? 'btn-primary' : 'btn-ghost'}`}
                                onClick={e => { e.stopPropagation(); togglePause(q) }}>
                                {q.is_paused ? '▶ Resume' : '⏸ Pause'}
                              </button>
                              <button className="btn btn-primary btn-sm" onClick={e => { e.stopPropagation(); onSelectQueue(q, selectedProject) }}>Jobs →</button>
                            </div>
                          </div>
                          <div style={{ display: 'flex', gap: '1.5rem', marginTop: '1rem', flexWrap: 'wrap' }}>
                            {[['pending', 'warning'], ['running', 'accent'], ['completed', 'success'], ['failed', 'danger']].map(([k, c]) => (
                              <div key={k}>
                                <div style={{ fontSize: '.7rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.06em' }}>{k}</div>
                                <div style={{ fontSize: '1.25rem', fontWeight: 700, color: `var(--${c})` }}>{m[k] ?? 0}</div>
                              </div>
                            ))}
                            <div>
                              <div style={{ fontSize: '.7rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.06em' }}>concurrency</div>
                              <div style={{ fontSize: '1.25rem', fontWeight: 700 }}>{q.concurrency_limit}</div>
                            </div>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )
              }
            </>
          )}
        </div>
      </div>

      {creatingProj && (
        <Modal title="New Project" onClose={() => setCreatingProj(false)}>
          {error && <div className="auth-error">{error}</div>}
          <form onSubmit={createProject}>
            <div className="form-group"><label className="form-label">Name *</label>
              <input id="proj-name" className="form-input" value={projForm.name} onChange={e => setProjForm(f => ({ ...f, name: e.target.value }))} required /></div>
            <div className="form-group"><label className="form-label">Slug *</label>
              <input id="proj-slug" className="form-input" value={projForm.slug} onChange={e => setProjForm(f => ({ ...f, slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, '-') }))} required /></div>
            <div className="form-actions">
              <button id="create-proj-submit" type="submit" className="btn btn-primary">Create</button>
              <button type="button" className="btn btn-ghost" onClick={() => setCreatingProj(false)}>Cancel</button>
            </div>
          </form>
        </Modal>
      )}

      {creatingQueue && (
        <Modal title="New Queue" onClose={() => setCreatingQueue(false)}>
          {error && <div className="auth-error">{error}</div>}
          <form onSubmit={createQueue}>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Name *</label>
                <input id="queue-name" className="form-input" value={queueForm.name} onChange={e => setQueueForm(f => ({ ...f, name: e.target.value }))} required /></div>
              <div className="form-group"><label className="form-label">Slug *</label>
                <input id="queue-slug" className="form-input" value={queueForm.slug} onChange={e => setQueueForm(f => ({ ...f, slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, '-') }))} required /></div>
            </div>
            <div className="form-group"><label className="form-label">Concurrency Limit</label>
              <input id="queue-concurrency" type="number" min="1" max="100" className="form-input" value={queueForm.concurrency_limit} onChange={e => setQueueForm(f => ({ ...f, concurrency_limit: e.target.value }))} /></div>
            <div className="form-actions">
              <button id="create-queue-submit" type="submit" className="btn btn-primary">Create</button>
              <button type="button" className="btn btn-ghost" onClick={() => setCreatingQueue(false)}>Cancel</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
