import { useCallback, useEffect, useState } from 'react'
import { Download, Search, Trash2, ChevronDown, ChevronUp } from 'lucide-react'
import { deleteVeilleSignal, exportVeilleExcel, fetchVeille } from '../api'
import type { VeilleSignal } from '../types'
import { ScoreBadge } from './Header'

export function VeilleBase() {
  const [signals, setSignals] = useState<VeilleSignal[]>([])
  const [search, setSearch] = useState('')
  const [diffusion, setDiffusion] = useState('')
  const [expanded, setExpanded] = useState<number | null>(null)
  const [exporting, setExporting] = useState(false)

  const load = useCallback(async () => {
    const data = await fetchVeille({
      search: search || undefined,
      diffusion: diffusion || undefined,
    })
    setSignals(data.signals)
  }, [search, diffusion])

  useEffect(() => {
    const t = setTimeout(load, 300)
    return () => clearTimeout(t)
  }, [load])

  const handleExport = async () => {
    setExporting(true)
    try {
      const blob = await exportVeilleExcel()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `OFA-Veille-base-${new Date().toISOString().slice(0, 10)}.xlsx`
      a.click()
      URL.revokeObjectURL(url)
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">Base de veille OFA</h2>
          <p className="text-slate-400 text-sm">
            {signals.length} signaux · structure Excel 18 colonnes
          </p>
        </div>
        <button
          type="button"
          onClick={handleExport}
          disabled={exporting}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm"
        >
          <Download className="w-4 h-4" />
          Exporter Excel
        </button>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
          <input
            placeholder="Rechercher…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
          />
        </div>
        <select
          value={diffusion}
          onChange={(e) => setDiffusion(e.target.value)}
          className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-slate-300"
        >
          <option value="">Toutes diffusions</option>
          <option value="CODIR">CODIR</option>
          <option value="Comité édito">Comité édito</option>
          <option value="Newsletter">Newsletter</option>
          <option value="Veille">Veille</option>
          <option value="Archive">Archive</option>
        </select>
      </div>

      <div className="space-y-2">
        {signals.map((s) => (
          <div
            key={s.ID}
            className="rounded-xl border border-white/10 bg-white/[0.02] overflow-hidden"
          >
            <button
              type="button"
              onClick={() => setExpanded(expanded === s.ID ? null : (s.ID ?? null))}
              className="w-full text-left p-4 flex items-start gap-3"
            >
              <ScoreBadge score={s['Score /10']} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold text-white">{s.Titre}</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  #{s.ID} · {s.Catégorie} · {s.Diffusion} · {s['Date publication']}
                </p>
              </div>
              {expanded === s.ID ? (
                <ChevronUp className="w-4 h-4 text-slate-500" />
              ) : (
                <ChevronDown className="w-4 h-4 text-slate-500" />
              )}
            </button>
            {expanded === s.ID && (
              <div className="px-4 pb-4 ml-12 text-xs space-y-2 border-t border-white/5 pt-3">
                <p className="text-slate-300">{s.Résumé}</p>
                <p>
                  <span className="text-slate-500">Impact :</span> {s['Impact OFA']} ·{' '}
                  <span className="text-slate-500">Persona :</span> {s.Persona}
                </p>
                <p>
                  <span className="text-slate-500">Opportunité :</span> {s['Opportunité OFA']}
                </p>
                {s.URL && (
                  <a href={s.URL} target="_blank" rel="noopener noreferrer" className="text-ofa-400">
                    {s.URL}
                  </a>
                )}
                <button
                  type="button"
                  onClick={async () => {
                    if (s.ID) {
                      await deleteVeilleSignal(s.ID)
                      load()
                    }
                  }}
                  className="flex items-center gap-1 text-red-400 mt-2"
                >
                  <Trash2 className="w-3 h-3" /> Supprimer
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
