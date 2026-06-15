import { Play, Loader2, Zap } from 'lucide-react'
import type { DashboardData } from '../types'
import { StatCard } from './Header'

interface DashboardProps {
  data: DashboardData | null
  loading: boolean
  running: boolean
  aiAvailable: boolean
  onRunPipeline: (mode: 'ai' | 'offline') => void
}

export function Dashboard({
  data,
  loading,
  running,
  aiAvailable,
  onRunPipeline,
}: DashboardProps) {
  if (loading || !data) {
    return <p className="text-slate-500">Chargement…</p>
  }

  const inboxNew = data.inbox.new ?? 0
  const last = data.last_pipeline

  return (
    <div className="space-y-8 animate-fade-in">
      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">Tableau de bord</h2>
          <p className="text-slate-400 text-sm mt-1">
            Automatisez la collecte, la qualification et la mise à jour de votre base veille OFA.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => onRunPipeline('offline')}
            disabled={running}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-ofa-600 hover:bg-ofa-500 text-white text-sm font-medium disabled:opacity-50"
          >
            {running ? <Loader2 className="w-4 h-4 animate-spin-slow" /> : <Play className="w-4 h-4" />}
            Lancer le pipeline
          </button>
          {aiAvailable && (
            <button
              type="button"
              onClick={() => onRunPipeline('ai')}
              disabled={running}
              className="flex items-center gap-2 px-5 py-2.5 rounded-xl border border-purple-500/40 bg-purple-500/10 text-purple-300 text-sm disabled:opacity-50"
            >
              <Zap className="w-4 h-4" />
              Pipeline IA
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Base veille" value={data.veille.total} subtitle="Signaux qualifiés" />
        <StatCard label="CODIR (≥9)" value={data.veille.codir} subtitle="Remontée stratégique" />
        <StatCard label="Inbox" value={inboxNew} subtitle="Articles à traiter" />
        <StatCard label="Sources actives" value={data.sources} subtitle={`${data.lenses} lentilles`} />
      </div>

      {last && (
        <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5">
          <h3 className="text-sm font-semibold text-white mb-3">Dernier pipeline</h3>
          <div className="grid sm:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-slate-500">Sources fetchées</p>
              <p className="text-white font-medium">{last.sources_fetched}</p>
            </div>
            <div>
              <p className="text-slate-500">Articles ingérés</p>
              <p className="text-white font-medium">{last.articles_ingested}</p>
            </div>
            <div>
              <p className="text-slate-500">Signaux qualifiés</p>
              <p className="text-white font-medium">{last.signals_qualified}</p>
            </div>
            <div>
              <p className="text-slate-500">Ajoutés à la base</p>
              <p className="text-emerald-400 font-medium">{last.signals_added}</p>
            </div>
          </div>
          {last.errors?.length > 0 && (
            <div className="mt-3 text-xs text-amber-400">
              {last.errors.map((e, i) => (
                <p key={i}>• {e}</p>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-6">
        <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5">
          <h3 className="text-sm font-semibold text-white mb-3">Par diffusion</h3>
          {Object.entries(data.veille.by_diffusion).map(([k, v]) => (
            <div key={k} className="flex justify-between text-sm py-1">
              <span className="text-slate-400">{k}</span>
              <span className="text-white">{v}</span>
            </div>
          ))}
        </div>
        <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5">
          <h3 className="text-sm font-semibold text-white mb-3">Par catégorie</h3>
          {Object.entries(data.veille.by_category).map(([k, v]) => (
            <div key={k} className="flex justify-between text-sm py-1">
              <span className="text-slate-400 truncate mr-2">{k}</span>
              <span className="text-white shrink-0">{v}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
