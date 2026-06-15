import { useCallback, useEffect, useState } from 'react'
import { ExternalLink, XCircle } from 'lucide-react'
import { fetchInbox, skipInboxItem } from '../api'
import type { InboxArticle } from '../types'

export function InboxPanel() {
  const [items, setItems] = useState<InboxArticle[]>([])
  const [status, setStatus] = useState('new')

  const load = useCallback(async () => {
    setItems(await fetchInbox(status))
  }, [status])

  useEffect(() => {
    load()
  }, [load])

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">Boîte de réception</h2>
          <p className="text-slate-400 text-sm">Articles collectés avant qualification.</p>
        </div>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-slate-300"
        >
          <option value="new">Nouveaux</option>
          <option value="qualified">Qualifiés</option>
          <option value="skipped">Ignorés</option>
          <option value="rejected">Rejetés</option>
        </select>
      </div>

      {items.length === 0 ? (
        <p className="text-slate-500 text-sm">Aucun article dans cette catégorie.</p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <div
              key={item.id}
              className="p-4 rounded-xl border border-white/10 bg-white/[0.02] flex gap-4"
            >
              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap gap-2 text-xs text-slate-500 mb-1">
                  <span>{item.source_type}</span>
                  {item.monitoring_source_name && <span>· {item.monitoring_source_name}</span>}
                  {item.lens_name && <span>· {item.lens_name}</span>}
                </div>
                <p className="text-white font-medium">{item.title}</p>
                <p className="text-xs text-slate-400 mt-1 line-clamp-2">
                  {item.summary || item.content}
                </p>
                {item.url && (
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs text-ofa-400 mt-2"
                  >
                    Ouvrir <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
              {status === 'new' && (
                <button
                  type="button"
                  onClick={async () => {
                    await skipInboxItem(item.id)
                    load()
                  }}
                  className="text-slate-500 hover:text-red-400 shrink-0"
                  title="Ignorer"
                >
                  <XCircle className="w-5 h-5" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
