import { useState, useEffect } from 'react'
import api from '../api'

export default function DashboardPage() {
  const [workers, setWorkers] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.workerMetrics().then(setWorkers).catch(() => {}).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="loading-center"><span className="spinner" /></div>

  return (
    <div>
      <div className="page-header">
        <h2>Overview</h2>
        <p>System-wide health and worker status</p>
      </div>

      <div className="stat-grid">
        <div className="stat-card accent">
          <div className="stat-label">Total Workers</div>
          <div className="stat-value">{workers?.total_workers ?? 0}</div>
          <div className="stat-sub">registered in cluster</div>
        </div>
        <div className="stat-card success">
          <div className="stat-label">Idle</div>
          <div className="stat-value">{workers?.idle ?? 0}</div>
          <div className="stat-sub">ready for jobs</div>
        </div>
        <div className="stat-card warning">
          <div className="stat-label">Busy</div>
          <div className="stat-value">{workers?.busy ?? 0}</div>
          <div className="stat-sub">executing jobs</div>
        </div>
        <div className="stat-card danger">
          <div className="stat-label">Dead</div>
          <div className="stat-value">{workers?.dead ?? 0}</div>
          <div className="stat-sub">missed heartbeat</div>
        </div>
        <div className="stat-card info">
          <div className="stat-label">Running Jobs</div>
          <div className="stat-value">{workers?.total_running_jobs ?? 0}</div>
          <div className="stat-sub">across all workers</div>
        </div>
      </div>

      <div className="card" style={{ marginTop: '1.5rem' }}>
        <div className="card-title">📡 Worker Cluster</div>
        {workers?.total_workers === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">🤖</div>
            <p>No workers registered yet. Start the worker service to begin processing jobs.</p>
          </div>
        ) : (
          <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
            {Array.from({ length: workers?.total_workers ?? 0 }, (_, i) => (
              <div key={i} className="stat-card" style={{ minWidth: 160 }}>
                <div className="stat-label">Worker {i + 1}</div>
                <span className={`badge badge-${i < (workers?.busy ?? 0) ? 'busy' : 'idle'}`}>
                  {i < (workers?.busy ?? 0) ? 'busy' : 'idle'}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card" style={{ marginTop: '1rem' }}>
        <div className="card-title">🚀 Quick Start</div>
        <ol style={{ paddingLeft: '1.25rem', color: 'var(--text-secondary)', fontSize: '.875rem', lineHeight: 2 }}>
          <li>Create an <strong style={{ color: 'var(--text-primary)' }}>Organization</strong></li>
          <li>Create a <strong style={{ color: 'var(--text-primary)' }}>Project</strong> inside it</li>
          <li>Create a <strong style={{ color: 'var(--text-primary)' }}>Queue</strong> inside the project</li>
          <li>Optionally add a <strong style={{ color: 'var(--text-primary)' }}>Retry Policy</strong> to the queue</li>
          <li>Submit <strong style={{ color: 'var(--text-primary)' }}>Jobs</strong> — watch them execute!</li>
        </ol>
      </div>
    </div>
  )
}
