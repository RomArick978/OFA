import { useState } from 'react'
import { Lock, Loader2, Shield } from 'lucide-react'
import { login } from '../api'

interface LoginProps {
  authEnabled: boolean
  whitelistCount: number
  onSuccess: () => void
}

export function Login({ authEnabled, whitelistCount, onSuccess }: LoginProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      await login(email, password)
      onSuccess()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur de connexion')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-6">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-ofa-500 to-ofa-700 flex items-center justify-center mx-auto shadow-lg shadow-ofa-500/30">
            <Shield className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white mt-4">OFA Veille</h1>
          <p className="text-slate-400 text-sm mt-1">Accès réservé — whitelist active</p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 space-y-4 backdrop-blur"
        >
          {authEnabled && (
            <p className="text-xs text-slate-500 text-center">
              {whitelistCount} email(s) autorisé(s)
            </p>
          )}

          {error && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs text-slate-500 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="vous@email.com"
              className="w-full px-4 py-3 rounded-xl border border-white/10 bg-white/[0.03] text-white text-sm focus:outline-none focus:ring-2 focus:ring-ofa-500/50"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-500 mb-1">Mot de passe</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-4 py-3 rounded-xl border border-white/10 bg-white/[0.03] text-white text-sm focus:outline-none focus:ring-2 focus:ring-ofa-500/50"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-gradient-to-r from-ofa-600 to-ofa-500 text-white font-semibold text-sm disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="w-5 h-5 animate-spin-slow" />
            ) : (
              <Lock className="w-5 h-5" />
            )}
            Se connecter
          </button>
        </form>
      </div>
    </div>
  )
}
