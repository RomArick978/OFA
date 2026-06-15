import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2, Filter } from 'lucide-react'
import { createLens, deleteLens, fetchLenses, fetchColumns } from '../api'
import type { Lens } from '../types'

export function LensesPanel() {
  const [lenses, setLenses] = useState<Lens[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [name, setName] = useState('')
  const [keywords, setKeywords] = useState('')
  const [selectedCats, setSelectedCats] = useState<string[]>([])
  const [minScore, setMinScore] = useState(5)

  const load = useCallback(async () => {
    const [l, cols] = await Promise.all([fetchLenses(), fetchColumns()])
    setLenses(l)
    setCategories(cols.categories)
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const handleAdd = async () => {
    if (!name.trim()) return
    const kws = keywords.split(/[,;]/).map((k) => k.trim()).filter(Boolean)
    await createLens(name, kws, selectedCats, minScore)
    setName('')
    setKeywords('')
    setSelectedCats([])
    load()
  }

  const toggleCat = (cat: string) => {
    setSelectedCats((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat],
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h2 className="text-2xl font-bold text-white flex items-center gap-2">
          <Filter className="w-6 h-6 text-ofa-400" />
          Lentilles d&apos;articles
        </h2>
        <p className="text-slate-400 text-sm mt-1">
          Filtrez les contenus par mots-clés et catégories avant qualification.
        </p>
      </div>

      <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5 space-y-4">
        <input
          placeholder="Nom de la lentille (ex. Vigilance BTP)"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="w-full px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
        />
        <input
          placeholder="Mots-clés séparés par virgule (urssaf, devoir de vigilance, provigis…)"
          value={keywords}
          onChange={(e) => setKeywords(e.target.value)}
          className="w-full px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
        />
        <div>
          <p className="text-xs text-slate-500 mb-2">Catégories cibles (optionnel)</p>
          <div className="flex flex-wrap gap-2">
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => toggleCat(cat)}
                className={`px-2 py-1 rounded-md text-xs ${
                  selectedCats.includes(cat)
                    ? 'bg-ofa-600/30 text-ofa-300 border border-ofa-500/40'
                    : 'bg-white/5 text-slate-400'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>
        <div className="flex items-center gap-3">
          <label className="text-sm text-slate-400">Score minimum</label>
          <input
            type="number"
            min={0}
            max={10}
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="w-20 px-2 py-1 rounded-lg border border-white/10 bg-white/[0.03] text-white text-sm"
          />
        </div>
        <button
          type="button"
          onClick={handleAdd}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-ofa-600 text-white text-sm"
        >
          <Plus className="w-4 h-4" />
          Créer la lentille
        </button>
      </div>

      <div className="space-y-3">
        {lenses.map((l) => (
          <div
            key={l.id}
            className="p-4 rounded-xl border border-white/10 bg-white/[0.02] flex justify-between gap-4"
          >
            <div>
              <p className="text-white font-medium">{l.name}</p>
              <p className="text-xs text-slate-400 mt-1">
                {l.keywords.join(' · ')} — score ≥ {l.min_score}
              </p>
              {l.categories.length > 0 && (
                <p className="text-xs text-slate-500 mt-1">{l.categories.join(', ')}</p>
              )}
            </div>
            <button
              type="button"
              onClick={async () => {
                await deleteLens(l.id)
                load()
              }}
              className="text-red-400 p-2"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
