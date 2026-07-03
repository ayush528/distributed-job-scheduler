import { useState, useEffect } from 'react'
import './index.css'
import api, { getToken, clearToken } from './api'
import AuthPage from './pages/AuthPage'
import DashboardPage from './pages/DashboardPage'
import OrgsPage from './pages/OrgsPage'
import QueuesPage from './pages/QueuesPage'
import JobsPage from './pages/JobsPage'
import MetricsPage from './pages/MetricsPage'
import DLQPage from './pages/DLQPage'

const NAV = [
  { id: 'dashboard',  label: 'Dashboard',      icon: '🏠', section: 'Overview' },
  { id: 'orgs',       label: 'Organizations',  icon: '🏢', section: 'Manage' },
  { id: 'queues',     label: 'Queues',         icon: '📋', section: 'Manage' },
  { id: 'jobs',       label: 'Jobs',           icon: '⚡', section: 'Manage' },
  { id: 'metrics',    label: 'Metrics',        icon: '📊', section: 'Observe' },
  { id: 'dlq',        label: 'Dead Letter',    icon: '☠️',  section: 'Observe' },
]

export default function App() {
  const [user, setUser] = useState(null)
  const [page, setPage] = useState('dashboard')
  const [checkingAuth, setCheckingAuth] = useState(true)

  // Shared context passed between pages
  const [selectedOrg, setSelectedOrg] = useState(null)
  const [selectedProject, setSelectedProject] = useState(null)
  const [selectedQueue, setSelectedQueue] = useState(null)

  useEffect(() => {
    if (getToken()) {
      api.me()
        .then(setUser)
        .catch(() => clearToken())
        .finally(() => setCheckingAuth(false))
    } else {
      setCheckingAuth(false)
    }
  }, [])

  function handleLogin(me) { setUser(me) }

  function handleLogout() {
    clearToken()
    setUser(null)
    setSelectedOrg(null)
    setSelectedProject(null)
    setSelectedQueue(null)
  }

  function handleSelectOrg(org) {
    setSelectedOrg(org)
    setSelectedProject(null)
    setSelectedQueue(null)
    setPage('queues')
  }

  function handleSelectQueue(queue, project) {
    setSelectedQueue(queue)
    if (project) setSelectedProject(project)
    setPage('jobs')
  }

  if (checkingAuth) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
      <span className="spinner" />
    </div>
  )

  if (!user) return <AuthPage onLogin={handleLogin} />

  const sections = [...new Set(NAV.map(n => n.section))]

  return (
    <div className="layout">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <h1>⚡ JobScheduler</h1>
          <span>DISTRIBUTED</span>
        </div>
        <nav className="sidebar-nav">
          {sections.map(sec => (
            <div key={sec}>
              <div className="nav-section-title">{sec}</div>
              {NAV.filter(n => n.section === sec).map(item => (
                <button
                  key={item.id}
                  id={`nav-${item.id}`}
                  className={`nav-item ${page === item.id ? 'active' : ''}`}
                  onClick={() => setPage(item.id)}
                >
                  <span className="nav-icon">{item.icon}</span>
                  {item.label}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div style={{ padding: '1rem', borderTop: '1px solid var(--border)', marginTop: 'auto' }}>
          <div style={{ fontSize: '.75rem', color: 'var(--text-muted)', marginBottom: '.5rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {user.email}
          </div>
          <button id="logout-btn" className="btn btn-ghost btn-sm" style={{ width: '100%' }} onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="main">
        {/* Context breadcrumb */}
        {(selectedOrg || selectedQueue) && (
          <div style={{ display: 'flex', gap: '.5rem', alignItems: 'center', marginBottom: '1rem', fontSize: '.8rem', color: 'var(--text-muted)' }}>
            {selectedOrg && <span>🏢 {selectedOrg.name}</span>}
            {selectedProject && <><span>›</span><span>📁 {selectedProject.name}</span></>}
            {selectedQueue && <><span>›</span><span>📋 {selectedQueue.name}</span></>}
          </div>
        )}

        {page === 'dashboard' && <DashboardPage />}
        {page === 'orgs' && <OrgsPage onSelectOrg={handleSelectOrg} selectedOrgId={selectedOrg?.id} />}
        {page === 'queues' && <QueuesPage selectedOrg={selectedOrg} onSelectQueue={handleSelectQueue} />}
        {page === 'jobs' && <JobsPage selectedQueue={selectedQueue} />}
        {page === 'metrics' && <MetricsPage selectedQueue={selectedQueue} selectedProject={selectedProject} />}
        {page === 'dlq' && <DLQPage selectedProject={selectedProject} />}
      </main>
    </div>
  )
}
