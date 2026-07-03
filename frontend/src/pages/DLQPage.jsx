import { useState, useEffect } from 'react'
import api from '../api'

export default function DLQPage({ selectedProject }) {
  const [entries, setEntries] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [offset, setOffset] = useState(0)
  const LIMIT = 15

  async function load(off = 0) {
    if (!selectedProject) return
    setLoading(true)
    try {
      const d = await api.listDLQ(selectedProject.id, `?limit=${LIMIT}&offset=${off}`)
      setEntries(d.items || [])
      setTotal(d.total || 0)
      setOffset(off)
    } finally { setLoading(false) }
  }

  useEffect(() => { load() }, [selectedProject])

  async function requeue(id) {
    try {
      await api.requeueDLQ(id)
      setEntries(prev => prev.map(e => e.id === id ? { ...e, is_requeued: true } : e))
    } catch (err) { alert(err.message) }
  }

  const fmt = (dt) => dt ? new Date(dt).toLocaleString() : '—'

  if (!selectedProject) return (
    <div className="card">
      <div className="empty-state">
        <div className="empty-icon">☠️</div>
        <p>Select a queue from the Queues page to set the active project, then view its DLQ.</p>
      </div>
    </div>
  )

  return (
    <div>
      <div className="page-header">
        <h2>Dead Letter Queue</h2>
        <p>Jobs that exhausted all retry attempts — project: <strong>{selectedProject.name}</strong></p>
      </div>

      <div className="card">
        {loading ? <div className="loading-center"><span className="spinner" /></div> :
          entries.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">✅</div>
              <p>No dead letter entries — all jobs are healthy!</p>
            </div>
          ) : (
            <>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Job ID</th><th>Reason</th><th>Failed At</th><th>Requeued</th><th>Action</th></tr>
                  </thead>
                  <tbody>
                    {entries.map(e => (
                      <tr key={e.id}>
                        <td className="td-mono">{e.job_id}</td>
                        <td style={{ color: 'var(--danger)', maxWidth: 300, wordBreak: 'break-word' }}>{e.reason}</td>
                        <td style={{ color: 'var(--text-muted)', fontSize: '.8rem' }}>{fmt(e.created_at)}</td>
                        <td>
                          {e.is_requeued
                            ? <span className="badge badge-completed">requeued</span>
                            : <span className="badge badge-dead">pending</span>}
                        </td>
                        <td>
                          {!e.is_requeued && (
                            <button className="btn btn-ghost btn-sm" onClick={() => requeue(e.id)}>↺ Requeue</button>
                          )}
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
        }
      </div>
    </div>
  )
}
