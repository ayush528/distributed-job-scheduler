import { useState } from 'react'
import api, { setToken, clearToken } from '../api'

export default function AuthPage({ onLogin }) {
  const [tab, setTab] = useState('login')
  const [form, setForm] = useState({ email: '', password: '', full_name: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const set = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }))

  async function submit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      if (tab === 'register') {
        await api.register({ email: form.email, password: form.password, full_name: form.full_name })
        setTab('login')
        setError('')
        return
      }
      const res = await api.login({ email: form.email, password: form.password })
      setToken(res.access_token)
      const me = await api.me()
      onLogin(me)
    } catch (err) {
      setError(err.message || 'Something went wrong')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-logo">
          <h1>⚡ JobScheduler</h1>
          <p>Distributed job orchestration platform</p>
        </div>

        <div className="auth-tab">
          <button className={tab === 'login' ? 'active' : ''} onClick={() => setTab('login')}>Sign In</button>
          <button className={tab === 'register' ? 'active' : ''} onClick={() => setTab('register')}>Register</button>
        </div>

        {error && <div className="auth-error">{error}</div>}

        <form onSubmit={submit}>
          {tab === 'register' && (
            <div className="form-group">
              <label className="form-label">Full Name</label>
              <input id="full_name" className="form-input" placeholder="Jane Doe" value={form.full_name} onChange={set('full_name')} />
            </div>
          )}
          <div className="form-group">
            <label className="form-label">Email</label>
            <input id="email" type="email" className="form-input" placeholder="you@example.com" value={form.email} onChange={set('email')} required />
          </div>
          <div className="form-group">
            <label className="form-label">Password</label>
            <input id="password" type="password" className="form-input" placeholder="••••••••" value={form.password} onChange={set('password')} required minLength={8} />
          </div>
          <button id="auth-submit" type="submit" className="btn btn-primary" style={{ width: '100%', justifyContent: 'center', marginTop: '.5rem' }} disabled={loading}>
            {loading ? <span className="spinner" /> : (tab === 'login' ? 'Sign In' : 'Create Account')}
          </button>
        </form>
      </div>
    </div>
  )
}
