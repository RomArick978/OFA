import { useCallback, useEffect, useState } from 'react'
import { Header } from './components/Header'
import { Dashboard } from './components/Dashboard'
import { SourcesPanel } from './components/SourcesPanel'
import { LensesPanel } from './components/LensesPanel'
import { InboxPanel } from './components/InboxPanel'
import { VeilleBase } from './components/VeilleBase'
import { DiffusionPanel } from './components/DiffusionPanel'
import { Login } from './components/Login'
import {
  checkHealth,
  fetchAuthMe,
  fetchAuthStatus,
  fetchDashboard,
  logout,
  runPipeline,
} from './api'
import type { DashboardData, Step } from './types'

function App() {
  const [step, setStep] = useState<Step>('dashboard')
  const [dashboard, setDashboard] = useState<DashboardData | null>(null)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [backendOk, setBackendOk] = useState(false)
  const [aiAvailable, setAiAvailable] = useState(false)
  const [authenticated, setAuthenticated] = useState(false)
  const [authEnabled, setAuthEnabled] = useState(false)
  const [whitelistCount, setWhitelistCount] = useState(0)
  const [userEmail, setUserEmail] = useState<string | null>(null)
  const [checkingAuth, setCheckingAuth] = useState(true)

  const checkAuth = useCallback(async () => {
    setCheckingAuth(true)
    try {
      const status = await fetchAuthStatus()
      setAuthEnabled(status.auth_enabled)
      setWhitelistCount(status.whitelist_count)

      if (!status.auth_enabled) {
        setAuthenticated(true)
        return
      }

      const me = await fetchAuthMe()
      setAuthenticated(!!me)
      setUserEmail(me?.email ?? null)
    } catch {
      setAuthenticated(false)
    } finally {
      setCheckingAuth(false)
    }
  }, [])

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const health = await checkHealth()
      if (!health) {
        setBackendOk(false)
        return
      }
      setBackendOk(true)
      setAiAvailable(health.ai_available)
      setAuthEnabled(health.auth_enabled ?? false)
      setDashboard(await fetchDashboard())
    } catch (e) {
      if (e instanceof Error && e.message.includes('401')) {
        setAuthenticated(false)
      } else {
        setError(e instanceof Error ? e.message : 'Erreur')
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    checkAuth()
  }, [checkAuth])

  useEffect(() => {
    if (authenticated) refresh()
  }, [authenticated, refresh])

  const handlePipeline = async (mode: 'ai' | 'offline') => {
    setRunning(true)
    setError(null)
    try {
      await runPipeline(mode)
      await refresh()
      setStep('veille')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erreur pipeline')
    } finally {
      setRunning(false)
    }
  }

  const handleLogout = async () => {
    await logout()
    setAuthenticated(false)
    setUserEmail(null)
  }

  if (checkingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center text-slate-500">
        Chargement…
      </div>
    )
  }

  if (authEnabled && !authenticated) {
    return (
      <Login
        authEnabled={authEnabled}
        whitelistCount={whitelistCount}
        onSuccess={() => {
          setAuthenticated(true)
          checkAuth()
        }}
      />
    )
  }

  const inboxNew = dashboard?.inbox?.new ?? 0

  return (
    <div className="min-h-screen flex flex-col">
      <Header
        step={step}
        onStepChange={(s) => {
          setStep(s)
          if (s === 'dashboard') refresh()
        }}
        veilleCount={dashboard?.veille.total ?? 0}
        inboxNew={inboxNew}
        backendOk={backendOk}
        aiAvailable={aiAvailable}
      />

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        {userEmail && (
          <div className="mb-4 flex items-center justify-between text-xs text-slate-500">
            <span>Connecté : {userEmail}</span>
            {authEnabled && (
              <button type="button" onClick={handleLogout} className="text-slate-400 hover:text-white">
                Déconnexion
              </button>
            )}
          </div>
        )}

        {error && (
          <div className="mb-6 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
            {error}
          </div>
        )}

        {!backendOk && (
          <div className="mb-6 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-300">
            Backend inaccessible. Lancez <code className="bg-black/20 px-1 rounded">start-backend.bat</code>
          </div>
        )}

        {step === 'dashboard' && (
          <Dashboard
            data={dashboard}
            loading={loading}
            running={running}
            aiAvailable={aiAvailable}
            onRunPipeline={handlePipeline}
          />
        )}
        {step === 'sources' && <SourcesPanel />}
        {step === 'lenses' && <LensesPanel />}
        {step === 'inbox' && <InboxPanel />}
        {step === 'veille' && <VeilleBase />}
        {step === 'diffusion' && <DiffusionPanel />}
      </main>

      <footer className="border-t border-white/5 py-4 text-center text-xs text-slate-600">
        Once For All · Veille automatisée · Accès whitelist
      </footer>
    </div>
  )
}

export default App
