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

export default function OrgsPage({ onSelectOrg, selectedOrgId }) {
  const [orgs, setOrgs] = useState([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ name: '', slug: '', description: '' })
  const [error, setError] = useState('')

  async function load() {
    // orgs are user-scoped; we fetch the one we know, or just list all
    // The API doesn't have a list-all orgs endpoint (by design), so we use
    // localStorage to remember created orgs
    const stored = JSON.parse(localStorage.getItem('orgs') || '[]')
    setOrgs(stored)
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  const set = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }))

  async function create(e) {
    e.preventDefault()
    setError('')
    try {
      const org = await api.createOrg(form)
      const updated = [...orgs, org]
      localStorage.setItem('orgs', JSON.stringify(updated))
      setOrgs(updated)
      setCreating(false)
      setForm({ name: '', slug: '', description: '' })
    } catch (err) {
      setError(err.message || 'Failed to create organization')
    }
  }

  async function remove(id) {
    if (!confirm('Delete this organization?')) return
    try {
      await api.deleteOrg(id)
      const updated = orgs.filter(o => o.id !== id)
      localStorage.setItem('orgs', JSON.stringify(updated))
      setOrgs(updated)
    } catch (err) { alert(err.message) }
  }

  if (loading) return <div className="loading-center"><span className="spinner" /></div>

  return (
    <div>
      <div className="topbar">
        <div className="page-header" style={{ margin: 0 }}>
          <h2>Organizations</h2>
          <p>Multi-tenant workspace isolation</p>
        </div>
        <button id="create-org-btn" className="btn btn-primary" onClick={() => setCreating(true)}>+ New Organization</button>
      </div>

      {orgs.length === 0 ? (
        <div className="card">
          <div className="empty-state">
            <div className="empty-icon">🏢</div>
            <p>No organizations yet. Create one to get started.</p>
          </div>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '1rem' }}>
          {orgs.map(org => (
            <div key={org.id} className={`card ${selectedOrgId === org.id ? 'card-selected' : ''}`}
              style={{ cursor: 'pointer', borderColor: selectedOrgId === org.id ? 'var(--accent)' : '' }}
              onClick={() => onSelectOrg(org)}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: '1rem' }}>{org.name}</div>
                  <div style={{ color: 'var(--text-muted)', fontSize: '.8rem', fontFamily: 'monospace' }}>{org.slug}</div>
                </div>
                <span className={`badge ${org.is_active ? 'badge-completed' : 'badge-cancelled'}`}>
                  {org.is_active ? 'active' : 'inactive'}
                </span>
              </div>
              {org.description && <p style={{ color: 'var(--text-secondary)', fontSize: '.875rem', marginTop: '.75rem' }}>{org.description}</p>}
              <div style={{ display: 'flex', gap: '.5rem', marginTop: '1rem' }}>
                <button className="btn btn-ghost btn-sm" onClick={e => { e.stopPropagation(); onSelectOrg(org) }}>View Projects →</button>
                <button className="btn btn-danger btn-sm" onClick={e => { e.stopPropagation(); remove(org.id) }}>Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {creating && (
        <Modal title="New Organization" onClose={() => setCreating(false)}>
          {error && <div className="auth-error">{error}</div>}
          <form onSubmit={create}>
            <div className="form-group">
              <label className="form-label">Name *</label>
              <input id="org-name" className="form-input" placeholder="Acme Corp" value={form.name} onChange={set('name')} required />
            </div>
            <div className="form-group">
              <label className="form-label">Slug *</label>
              <input id="org-slug" className="form-input" placeholder="acme-corp" value={form.slug} onChange={e => setForm(f => ({ ...f, slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, '-') }))} required />
            </div>
            <div className="form-group">
              <label className="form-label">Description</label>
              <input id="org-desc" className="form-input" placeholder="Optional description" value={form.description} onChange={set('description')} />
            </div>
            <div className="form-actions">
              <button id="create-org-submit" type="submit" className="btn btn-primary">Create</button>
              <button type="button" className="btn btn-ghost" onClick={() => setCreating(false)}>Cancel</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
