import React, { useState, useEffect } from 'react'
import { DotGrid } from './DotGrid'

type Props = {
  backendUrl: string
}

export default function LoginPage({ backendUrl }: Props) {
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const errParam = params.get('error')
    if (errParam) {
      if (errParam.includes('not_configured')) {
        setError('OAuth provider is not configured on the backend. Please use email & password.')
      } else {
        setError(`Authentication error: ${errParam}`)
      }
    }
  }, [])

  const oauth = (provider: string) => {
    window.location.href = `${backendUrl}/auth/${provider}`
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (!email || !password) {
      setError('Please enter both email and password.')
      return
    }

    if (authMode === 'signup' && password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setLoading(true)
    try {
      const endpoint = authMode === 'signup' ? `${backendUrl}/auth/register` : `${backendUrl}/auth/login`
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      })

      if (!response.ok) {
        const body = await response.json()
        setError(body.detail || 'Authentication failed.')
        return
      }

      const data = await response.json()
      localStorage.setItem('token', data.token)
      window.location.href = '/'
    } catch (err) {
      console.error(err)
      setError('Unable to reach authentication server.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="relative min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-4 py-10 overflow-hidden">
      <div className="absolute inset-0 z-0 pointer-events-none opacity-45">
        <DotGrid
          dotSize={5}
          gap={15}
          baseColor="#2F293A"
          activeColor="#5227FF"
          proximity={120}
          shockRadius={250}
          shockStrength={5}
          resistance={750}
          returnDuration={1.5}
        />
      </div>

      <div className="relative z-10 w-full max-w-6xl rounded-[2rem] border border-slate-800/80 bg-slate-900/95 shadow-[0_16px_80px_rgba(0,0,0,0.65)] p-4 sm:p-8 lg:p-10">
        <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-start">
          <div className="rounded-[1.75rem] border border-slate-800/70 bg-gradient-to-br from-slate-900 via-slate-900 to-slate-950/80 p-8 sm:p-10">
            <div className="inline-flex items-center rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.25em] text-sky-300">
              Investigate with AI
            </div>
            <h1 className="mt-6 text-3xl font-semibold tracking-tight text-slate-100 sm:text-4xl">
              Turn raw evidence into a connected investigation story.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-7 text-slate-400">
              AI Forensics Copilot helps analysts collect evidence, extract entities, map relationships, and surface risk signals in a single workspace.
            </p>

            <div className="mt-8 space-y-4">
              <div className="rounded-2xl border border-slate-800/70 bg-slate-950/60 p-4">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-200">Correlate evidence</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">Link documents, entities, and graph relationships to reveal hidden connections across cases.</p>
              </div>
              <div className="rounded-2xl border border-slate-800/70 bg-slate-950/60 p-4">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-200">Accelerate triage</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">Use AI-assisted workflows to summarize findings, prioritize indicators, and guide next steps.</p>
              </div>
              <div className="rounded-2xl border border-slate-800/70 bg-slate-950/60 p-4">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-200">Work securely</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">Keep case material private to your account while collaborating through a shared investigation experience.</p>
              </div>
            </div>
          </div>

          <div className="w-full max-w-lg mx-auto lg:mx-0">
            <div className="flex flex-col gap-6">
              <div className="text-center lg:text-left">
                <h2 className="text-3xl font-bold text-slate-100">AI Forensics Copilot</h2>
                <p className="mt-3 text-slate-400">Sign in to access your investigation workspace and upload evidence.</p>
              </div>

              <div className="grid gap-3">
                <button
                  type="button"
                  onClick={() => oauth('google')}
                  className="flex items-center justify-center gap-3 rounded-2xl bg-white px-4 py-3 text-slate-950 font-semibold transition hover:bg-slate-100"
                >
                  <img src="https://www.google.com/favicon.ico" alt="Google" className="h-5 w-5" />
                  Continue with Google
                </button>

                <button
                  type="button"
                  onClick={() => oauth('github')}
                  className="flex items-center justify-center gap-3 rounded-2xl bg-slate-800 px-4 py-3 text-slate-100 font-semibold transition hover:bg-slate-700"
                >
                  <img src="https://github.githubassets.com/favicons/favicon.png" alt="GitHub" className="h-5 w-5" />
                  Continue with GitHub
                </button>
              </div>

              <div className="relative flex py-2 items-center">
                <div className="flex-grow border-t border-slate-800/60"></div>
                <span className="flex-shrink mx-4 text-slate-500 text-xs uppercase tracking-wider font-semibold">Or continue with email</span>
                <div className="flex-grow border-t border-slate-800/60"></div>
              </div>

              <div className="rounded-3xl border border-slate-800/80 bg-slate-950/70 p-6">
                <div className="flex items-center justify-between gap-4 mb-6">
                  <div>
                    <h3 className="text-sm font-semibold uppercase tracking-wide text-sky-400">Continue with email & password</h3>
                    <p className="mt-2 text-sm text-slate-400">Sign in to your account or create one with the same secure backend.</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setAuthMode((prev) => (prev === 'login' ? 'signup' : 'login'))}
                    className="text-xs font-semibold uppercase tracking-wide text-slate-100 hover:text-sky-300 whitespace-nowrap"
                  >
                    {authMode === 'login' ? 'Create account' : 'Sign in instead'}
                  </button>
                </div>

                <form onSubmit={handleSubmit} className="space-y-4">
                  {error && (
                    <div className="rounded-xl border border-rose-500/30 bg-rose-950/30 px-4 py-3 text-sm text-rose-200">
                      {error}
                    </div>
                  )}

                  <label className="block text-sm font-medium text-slate-200">
                    Email
                    <input
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="mt-2 w-full rounded-2xl border border-slate-800/80 bg-slate-900 px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-sky-500"
                      required
                    />
                  </label>

                  <label className="block text-sm font-medium text-slate-200">
                    Password
                    <input
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="mt-2 w-full rounded-2xl border border-slate-800/80 bg-slate-900 px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-sky-500"
                      required
                    />
                  </label>

                  {authMode === 'signup' && (
                    <label className="block text-sm font-medium text-slate-200">
                      Confirm Password
                      <input
                        type="password"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder="••••••••"
                        className="mt-2 w-full rounded-2xl border border-slate-800/80 bg-slate-900 px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-sky-500"
                        required
                      />
                    </label>
                  )}

                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full rounded-2xl bg-sky-500 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {loading ? 'Processing…' : authMode === 'login' ? 'Continue with email' : 'Create account'}
                  </button>
                </form>
              </div>

              <div className="rounded-3xl border border-slate-800/80 bg-slate-950/70 p-6">
                <h3 className="text-sm font-semibold uppercase tracking-wide text-sky-400">Why sign in?</h3>
                <ul className="mt-4 space-y-3 text-sm text-slate-400">
                  <li>• Your cases and evidence are stored privately for your account.</li>
                  <li>• Only you can access your uploaded files and investigations.</li>
                  <li>• Agent and graph tools work only after signing in.</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
