import {
  LayoutDashboard,
  Rss,
  Filter,
  Inbox,
  Database,
  Share2,
  Target,
} from 'lucide-react'
import type { Step } from '../types'

const STEPS: { id: Step; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'dashboard', label: 'Tableau de bord', icon: LayoutDashboard },
  { id: 'sources', label: 'Sources', icon: Rss },
  { id: 'lenses', label: 'Lentilles', icon: Filter },
  { id: 'inbox', label: 'Boîte de réception', icon: Inbox },
  { id: 'veille', label: 'Base veille', icon: Database },
  { id: 'diffusion', label: 'Diffusion', icon: Share2 },
]

interface HeaderProps {
  step: Step
  onStepChange: (step: Step) => void
  veilleCount: number
  inboxNew: number
  backendOk: boolean
  aiAvailable: boolean
}

export function Header({
  step,
  onStepChange,
  veilleCount,
  inboxNew,
  backendOk,
  aiAvailable,
}: HeaderProps) {
  return (
    <header className="border-b border-white/10 bg-ofa-950/80 backdrop-blur-xl sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-6 py-4">
        <div className="flex items-center justify-between gap-4 flex-wrap">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-ofa-500 to-ofa-700 flex items-center justify-center shadow-lg shadow-ofa-500/20">
              <Target className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white tracking-tight">OFA Veille</h1>
              <p className="text-xs text-slate-400">Plateforme automatisée · Veille &amp; diffusion</p>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="text-slate-400">{veilleCount} signaux</span>
            {inboxNew > 0 && (
              <span className="px-2 py-0.5 rounded-full bg-ofa-600/30 text-ofa-300">
                {inboxNew} en attente
              </span>
            )}
            <span
              className={`px-2.5 py-1 rounded-full ${
                backendOk ? 'bg-emerald-500/15 text-emerald-400' : 'bg-red-500/15 text-red-400'
              }`}
            >
              {backendOk ? (aiAvailable ? 'API + IA' : 'API') : 'Hors ligne'}
            </span>
          </div>
        </div>
        <nav className="flex gap-1 mt-4 overflow-x-auto pb-1">
          {STEPS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => onStepChange(id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium whitespace-nowrap transition-all ${
                step === id
                  ? 'bg-ofa-600/30 text-white border border-ofa-500/40'
                  : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </nav>
      </div>
    </header>
  )
}

export function ScoreBadge({ score }: { score?: number }) {
  const s = score ?? 0
  let cls = 'bg-slate-500/20 text-slate-300'
  if (s >= 9) cls = 'bg-red-500/20 text-red-300 ring-1 ring-red-500/30'
  else if (s >= 7) cls = 'bg-amber-500/20 text-amber-300'
  else if (s >= 5) cls = 'bg-blue-500/20 text-blue-300'
  return (
    <span className={`inline-flex px-2 py-0.5 rounded-md text-xs font-bold ${cls}`}>
      {s}/10
    </span>
  )
}

export function StatCard({
  label,
  value,
  subtitle,
}: {
  label: string
  value: number | string
  subtitle?: string
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/5 p-5">
      <p className="text-xs text-slate-400 uppercase tracking-wider">{label}</p>
      <p className="text-3xl font-bold text-white mt-1">{value}</p>
      {subtitle && <p className="text-xs text-slate-500 mt-1">{subtitle}</p>}
    </div>
  )
}
