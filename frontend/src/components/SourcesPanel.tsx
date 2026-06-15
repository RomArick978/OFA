import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2, RefreshCw, Rss, Globe, Bell, Users } from 'lucide-react'
import { createSource, deleteSource, fetchSourceNow, fetchSources, fetchLenses } from '../api'
import type { Lens, MonitoringSource } from '../types'

const SOURCE_TYPES = [
  { id: 'rss', label: 'Flux RSS', icon: Rss, hint: 'URL du flux RSS (presse, blogs…)' },
  { id: 'google_alerts', label: 'Google Alerts', icon: Bell, hint: 'URL RSS depuis Google Alerts' },
  { id: 'web', label: 'Page web', icon: Globe, hint: 'URL d\'un article ou page à scraper' },
  { id: 'linkedin', label: 'LinkedIn', icon: Users, hint: 'URL publique d\'un post LinkedIn' },
] as const

export function SourcesPanel() {
  const [sources, setSources] = useState<MonitoringSource[]>([])
  const [lenses, setLenses] = useState<Lens[]>([])
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [sourceType, setSourceType] = useState<MonitoringSource['source_type']>('rss')
  const [lensId, setLensId] = useState<number | ''>('')
  const [fetching, setFetching] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    const [s, l] = await Promise.all([fetchSources(), fetchLenses()])
    setSources(s)
    setLenses(l)
  }, [])

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [load])

  const handleAdd = async () => {
    if (!name.trim() || !url.trim()) return
    setError(null)
    try {
      await createSource(name, sourceType, url, lensId || null)
      setName('')
      setUrl('')
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erreur')
    }
  }

  const handleFetch = async (id: number) => {
    setFetching(id)
    try {
      await fetchSourceNow(id)
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erreur fetch')
    } finally {
      setFetching(null)
    }
  }

  const typeInfo = SOURCE_TYPES.find((t) => t.id === sourceType)

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h2 className="text-2xl font-bold text-white">Sources de veille</h2>
        <p className="text-slate-400 text-sm mt-1">
          RSS, Google Alerts, pages web et publications LinkedIn publiques.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5 space-y-4">
        <h3 className="text-sm font-semibold text-white">Ajouter une source</h3>
        <div className="grid sm:grid-cols-4 gap-2">
          {SOURCE_TYPES.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setSourceType(id)}
              className={`flex items-center gap-2 p-3 rounded-lg border text-sm ${
                sourceType === id
                  ? 'border-ofa-500/50 bg-ofa-600/15 text-white'
                  : 'border-white/10 text-slate-400 hover:border-white/20'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </div>
        <p className="text-xs text-slate-500">{typeInfo?.hint}</p>
        <div className="grid md:grid-cols-3 gap-3">
          <input
            placeholder="Nom (ex. Batipresse RSE)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
          />
          <input
            placeholder="URL"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white md:col-span-1"
          />
          <select
            value={lensId}
            onChange={(e) => setLensId(e.target.value ? Number(e.target.value) : '')}
            className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-slate-300"
          >
            <option value="">Aucune lentille</option>
            {lenses.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        </div>
        <button
          type="button"
          onClick={handleAdd}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-ofa-600 text-white text-sm"
        >
          <Plus className="w-4 h-4" />
          Ajouter
        </button>
      </div>

      <div className="space-y-2">
        {sources.length === 0 ? (
          <p className="text-slate-500 text-sm">Aucune source configurée</p>
        ) : (
          sources.map((s) => {
            const Icon = SOURCE_TYPES.find((t) => t.id === s.source_type)?.icon ?? Rss
            return (
              <div
                key={s.id}
                className="flex items-center gap-4 p-4 rounded-xl border border-white/10 bg-white/[0.02]"
              >
                <Icon className="w-5 h-5 text-ofa-400 shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-white font-medium">{s.name}</p>
                  <p className="text-xs text-slate-500 truncate">{s.url}</p>
                  <p className="text-xs text-slate-600 mt-0.5">
                    {s.lens_name ? `Lentille : ${s.lens_name} · ` : ''}
                    {s.inbox_count ?? 0} en inbox ·{' '}
                    {s.last_fetched_at
                      ? new Date(s.last_fetched_at).toLocaleString('fr-FR')
                      : 'jamais fetché'}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleFetch(s.id)}
                  disabled={fetching !== null}
                  className="p-2 rounded-lg bg-ofa-600/20 text-ofa-300"
                >
                  <RefreshCw className={`w-4 h-4 ${fetching === s.id ? 'animate-spin-slow' : ''}`} />
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await deleteSource(s.id)
                    load()
                  }}
                  className="p-2 rounded-lg bg-red-500/10 text-red-400"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
