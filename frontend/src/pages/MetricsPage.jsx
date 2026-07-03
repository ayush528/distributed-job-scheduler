import { useState, useEffect } from 'react'
import api from '../api'
import { Doughnut, Bar } from 'react-chartjs-2'
import {
  Chart as ChartJS, ArcElement, Tooltip, Legend,
  CategoryScale, LinearScale, BarElement,
} from 'chart.js'

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement)

const COLORS = {
  pending:   '#f59e0b',
  running:   '#6366f1',
  completed: '#22c55e',
  failed:    '#ef4444',
  dead:      '#64748b',
  cancelled: '#475569',
}

export default function MetricsPage({ selectedQueue, selectedProject }) {
  const [qm, setQm] = useState(null)
  const [pm, setPm] = useState(null)
  const [wm, setWm] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    const tasks = [api.workerMetrics().then(setWm).catch(() => {})]
    if (selectedQueue) tasks.push(api.queueMetrics(selectedQueue.id).then(setQm).catch(() => {}))
    if (selectedProject) tasks.push(api.projectMetrics(selectedProject.id).then(setPm).catch(() => {}))
    Promise.all(tasks).finally(() => setLoading(false))
  }, [selectedQueue, selectedProject])

  if (loading) return <div className="loading-center"><span className="spinner" /></div>

  const queueChartData = qm ? {
    labels: ['Pending', 'Running', 'Completed', 'Failed', 'Dead', 'Cancelled'],
    datasets: [{
      data: [qm.pending, qm.running, qm.completed, qm.failed, qm.dead, qm.cancelled ?? 0],
      backgroundColor: Object.values(COLORS),
      borderWidth: 0,
    }]
  } : null

  const workerChartData = wm ? {
    labels: ['Idle', 'Busy', 'Dead'],
    datasets: [{
      data: [wm.idle, wm.busy, wm.dead],
      backgroundColor: [COLORS.completed, COLORS.running, COLORS.dead],
      borderWidth: 0,
    }]
  } : null

  const projectBarData = pm?.queues?.length ? {
    labels: pm.queues.map(q => q.slug || q.name || 'queue'),
    datasets: [
      { label: 'Pending', data: pm.queues.map(q => q.pending ?? 0), backgroundColor: COLORS.pending },
      { label: 'Completed', data: pm.queues.map(q => q.completed ?? 0), backgroundColor: COLORS.completed },
      { label: 'Failed', data: pm.queues.map(q => q.failed ?? 0), backgroundColor: COLORS.failed },
    ]
  } : null

  const chartOpts = {
    plugins: { legend: { labels: { color: '#8b92a8', font: { size: 11 } } } },
    maintainAspectRatio: false,
  }
  const barOpts = {
    ...chartOpts,
    scales: {
      x: { ticks: { color: '#8b92a8' }, grid: { color: '#252b3b' } },
      y: { ticks: { color: '#8b92a8' }, grid: { color: '#252b3b' }, beginAtZero: true },
    },
  }

  return (
    <div>
      <div className="page-header">
        <h2>Metrics</h2>
        <p>Real-time job and worker analytics</p>
      </div>

      {/* Worker stats */}
      <div className="stat-grid" style={{ marginBottom: '1.5rem' }}>
        {[
          ['Total Workers', wm?.total_workers ?? 0, 'accent'],
          ['Idle', wm?.idle ?? 0, 'success'],
          ['Busy', wm?.busy ?? 0, 'warning'],
          ['Dead', wm?.dead ?? 0, 'danger'],
          ['Running Jobs', wm?.total_running_jobs ?? 0, 'info'],
        ].map(([label, val, cls]) => (
          <div key={label} className={`stat-card ${cls}`}>
            <div className="stat-label">{label}</div>
            <div className="stat-value">{val}</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1rem' }}>
        {/* Worker doughnut */}
        {wm && (
          <div className="card">
            <div className="card-title">🤖 Worker Status</div>
            <div className="chart-wrap"><Doughnut data={workerChartData} options={chartOpts} /></div>
          </div>
        )}

        {/* Queue doughnut */}
        {qm ? (
          <div className="card">
            <div className="card-title">📋 Queue: {selectedQueue?.name}</div>
            <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
              {Object.entries(COLORS).map(([k, c]) => qm[k] !== undefined && (
                <div key={k} style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '1.25rem', fontWeight: 700, color: c }}>{qm[k]}</div>
                  <div style={{ fontSize: '.7rem', color: 'var(--text-muted)', textTransform: 'capitalize' }}>{k}</div>
                </div>
              ))}
            </div>
            <div className="chart-wrap"><Doughnut data={queueChartData} options={chartOpts} /></div>
          </div>
        ) : (
          <div className="card">
            <div className="empty-state"><div className="empty-icon">📊</div><p>Select a queue to see its metrics.</p></div>
          </div>
        )}

        {/* Project bar chart */}
        {pm && projectBarData ? (
          <div className="card" style={{ gridColumn: '1 / -1' }}>
            <div className="card-title">📁 Project Breakdown — {pm.total_jobs} total jobs</div>
            <div style={{ height: 220 }}><Bar data={projectBarData} options={barOpts} /></div>
          </div>
        ) : selectedProject ? (
          <div className="card" style={{ gridColumn: '1 / -1' }}>
            <div className="empty-state"><div className="empty-icon">📈</div><p>No data yet for this project.</p></div>
          </div>
        ) : null}
      </div>
    </div>
  )
}
