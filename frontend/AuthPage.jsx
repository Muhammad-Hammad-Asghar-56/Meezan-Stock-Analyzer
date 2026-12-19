import React, {useState} from 'react'
import {accountHref, api} from './account.js'

export default function AuthPage({signup, fund, investments}) {
  const [visible, setVisible] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const title = signup ? 'Create your account' : 'Sign in'
  const dashboard = accountHref('/', fund, investments)
  const alternate = accountHref(signup ? '/signin' : '/signup', fund, investments)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    try {
      await api(signup ? 'account/register' : 'account/login', 'POST', fields)
      window.location.replace(dashboard)
    } catch (failure) {
      setError(failure.message)
      setBusy(false)
    }
  }

  return <div className="auth-page">
    <header>
      <a className="brand" href={dashboard}><i aria-hidden="true">↗</i> Fundscope</a>
      <a className="auth-back" href={dashboard}>Back to dashboard</a>
    </header>
    <main className="auth-main">
      <section className="auth-card" aria-labelledby="account-title">
        <h1 id="account-title">{title}</h1>
        <p>{signup ? 'Save investments and track how they perform over time.' : 'Access your saved investments and fund comparisons.'}</p>
        <form className="auth-form" onSubmit={submit}>
          <label htmlFor="auth-username">Username</label>
          <input id="auth-username" name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} required
            minLength={signup ? 3 : undefined} maxLength={32} pattern={signup ? '[a-zA-Z0-9_\\-]{3,32}' : undefined}
            aria-describedby={signup ? 'username-hint' : undefined} />
          {signup && <small id="username-hint">3–32 letters, numbers, underscores or hyphens.</small>}
          <label htmlFor="auth-password">Password</label>
          <div className="auth-password">
            <input id="auth-password" name="password" type={visible ? 'text' : 'password'} required
              minLength={signup ? 12 : undefined} maxLength={128} autoComplete={signup ? 'new-password' : 'current-password'}
              aria-describedby={signup ? 'password-hint' : undefined} />
            <button type="button" aria-controls="auth-password" onClick={() => setVisible(value => !value)}>
              {visible ? 'Hide password' : 'Show password'}
            </button>
          </div>
          {signup && <small id="password-hint">At least 12 characters.</small>}
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="active auth-submit" disabled={busy} aria-busy={busy}>
            {busy ? (signup ? 'Creating account…' : 'Signing in…') : (signup ? 'Create account' : 'Sign in')}
          </button>
        </form>
        <p className="auth-switch">{signup ? 'Already have an account? ' : 'New to Fundscope? '}
          <a href={alternate}>{signup ? 'Sign in' : 'Create an account'}</a>
        </p>
      </section>
    </main>
  </div>
}
