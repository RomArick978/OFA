import { useCallback, useEffect, useState } from 'react'
import { Copy, Check, Send, Mail, Plus, Trash2, Loader2, AlertCircle, Users } from 'lucide-react'
import {
  createRecipient,
  deleteRecipient,
  fetchDiffusionChannels,
  fetchDiffusionPack,
  fetchEmailConfig,
  fetchEmailLog,
  fetchRecipients,
  markDiffused,
  sendDiffusionEmail,
} from '../api'
import type { DiffusionPack, DiffusionRecipient, EmailConfig, EmailLogEntry } from '../types'
import { ScoreBadge } from './Header'

export function DiffusionPanel() {
  const [channels, setChannels] = useState<string[]>([])
  const [channel, setChannel] = useState('CODIR')
  const [pack, setPack] = useState<DiffusionPack | null>(null)
  const [copied, setCopied] = useState(false)
  const [minScore, setMinScore] = useState(0)
  const [emailConfig, setEmailConfig] = useState<EmailConfig | null>(null)
  const [recipients, setRecipients] = useState<DiffusionRecipient[]>([])
  const [emailLog, setEmailLog] = useState<EmailLogEntry[]>([])
  const [extraTo, setExtraTo] = useState('')
  const [cc, setCc] = useState('')
  const [subject, setSubject] = useState('')
  const [intro, setIntro] = useState('')
  const [newEmail, setNewEmail] = useState('')
  const [newName, setNewName] = useState('')
  const [sending, setSending] = useState(false)
  const [sendSuccess, setSendSuccess] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchDiffusionChannels().then((c) => {
      setChannels(c)
      if (c.length) setChannel(c.includes('CODIR') ? 'CODIR' : c[0])
    })
    fetchEmailConfig().then(setEmailConfig)
    fetchEmailLog().then(setEmailLog)
  }, [])

  const loadRecipients = useCallback(async () => {
    setRecipients(await fetchRecipients(channel))
  }, [channel])

  const load = useCallback(async () => {
    const p = await fetchDiffusionPack(channel, minScore)
    setPack(p)
    setSubject(`Veille OFA — ${channel} — ${new Date().toISOString().slice(0, 10)}`)
  }, [channel, minScore])

  useEffect(() => {
    load()
    loadRecipients()
  }, [load, loadRecipients])

  const handleCopy = async () => {
    if (!pack) return
    await navigator.clipboard.writeText(pack.markdown)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleMarkAll = async () => {
    if (!pack) return
    const ids = pack.signals.map((s) => s.ID).filter((id): id is number => id != null)
    await markDiffused(ids, channel)
    load()
  }

  const handleAddRecipient = async () => {
    if (!newEmail.trim()) return
    setError(null)
    try {
      await createRecipient(channel, newEmail.trim(), newName.trim() || undefined)
      setNewEmail('')
      setNewName('')
      loadRecipients()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erreur')
    }
  }

  const handleSendEmail = async () => {
    setSending(true)
    setError(null)
    setSendSuccess(null)
    try {
      const extra = extraTo
        .split(/[,;]/)
        .map((e) => e.trim())
        .filter(Boolean)
      const ccList = cc
        .split(/[,;]/)
        .map((e) => e.trim())
        .filter(Boolean)

      const result = await sendDiffusionEmail({
        channel,
        to: extra,
        cc: ccList,
        subject: subject || undefined,
        intro: intro || undefined,
        min_score: minScore,
        mark_diffused: true,
        use_saved_recipients: true,
      })

      setSendSuccess(`Email envoyé à ${result.recipients.join(', ')} (${result.signal_count} signaux)`)
      setEmailLog(await fetchEmailLog())
      load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erreur envoi')
    } finally {
      setSending(false)
    }
  }

  const channelRecipients = recipients.filter((r) => r.channel === channel)

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h2 className="text-2xl font-bold text-white">Diffusion</h2>
        <p className="text-slate-400 text-sm mt-1">
          Préparez, envoyez par email et partagez les signaux par canal.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}
      {sendSuccess && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {sendSuccess}
        </div>
      )}

      <div className="flex flex-wrap gap-3 items-center">
        <select
          value={channel}
          onChange={(e) => setChannel(e.target.value)}
          className="px-4 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-white text-sm"
        >
          {channels.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <div className="flex items-center gap-2 text-sm text-slate-400">
          Score min.
          <input
            type="number"
            min={0}
            max={10}
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="w-16 px-2 py-1 rounded border border-white/10 bg-white/[0.03] text-white"
          />
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-white/5 text-slate-300 text-sm hover:bg-white/10"
        >
          {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4" />}
          Copier
        </button>
        <button
          type="button"
          onClick={handleMarkAll}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-ofa-600/20 text-ofa-300 text-sm"
        >
          <Send className="w-4 h-4" />
          Marquer diffusé
        </button>
      </div>

      {/* Email section */}
      <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Mail className="w-4 h-4 text-ofa-400" />
            Envoi par email
          </h3>
          {emailConfig && (
            <span
              className={`text-xs px-2 py-1 rounded-full ${
                emailConfig.configured
                  ? 'bg-emerald-500/15 text-emerald-400'
                  : 'bg-amber-500/15 text-amber-400'
              }`}
            >
              {emailConfig.configured
                ? `SMTP OK · ${emailConfig.from_email}`
                : 'SMTP non configuré'}
            </span>
          )}
        </div>

        {!emailConfig?.configured && (
          <div className="flex items-start gap-2 text-xs text-amber-300 bg-amber-500/10 rounded-lg p-3">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>
              Configurez SMTP dans <code className="bg-black/20 px-1 rounded">backend/.env</code>{' '}
              (SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM). Ex. Microsoft 365 :{' '}
              smtp.office365.com:587
            </span>
          </div>
        )}

        <div>
          <p className="text-xs text-slate-500 mb-2 flex items-center gap-1">
            <Users className="w-3.5 h-3.5" />
            Destinataires enregistrés — {channel}
          </p>
          <div className="flex flex-wrap gap-2 mb-3">
            {channelRecipients.length === 0 ? (
              <span className="text-xs text-slate-600">Aucun destinataire pour ce canal</span>
            ) : (
              channelRecipients.map((r) => (
                <span
                  key={r.id}
                  className="inline-flex items-center gap-2 px-3 py-1 rounded-lg bg-ofa-600/15 text-ofa-300 text-xs"
                >
                  {r.name ? `${r.name} <${r.email}>` : r.email}
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteRecipient(r.id)
                      loadRecipients()
                    }}
                    className="text-red-400 hover:text-red-300"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </span>
              ))
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <input
              placeholder="email@entreprise.com"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              className="flex-1 min-w-[180px] px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
            />
            <input
              placeholder="Nom (optionnel)"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="w-40 px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
            />
            <button
              type="button"
              onClick={handleAddRecipient}
              className="flex items-center gap-1 px-3 py-2 rounded-lg bg-white/5 text-slate-300 text-sm"
            >
              <Plus className="w-4 h-4" />
              Ajouter
            </button>
          </div>
        </div>

        <div className="grid md:grid-cols-2 gap-3">
          <input
            placeholder="Destinataires supplémentaires (séparés par virgule)"
            value={extraTo}
            onChange={(e) => setExtraTo(e.target.value)}
            className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
          />
          <input
            placeholder="CC (optionnel)"
            value={cc}
            onChange={(e) => setCc(e.target.value)}
            className="px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
          />
        </div>
        <input
          placeholder="Objet de l'email"
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
          className="w-full px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white"
        />
        <textarea
          placeholder="Message d'introduction (optionnel) — ex. Bonjour, voici la sélection veille OFA de la semaine…"
          value={intro}
          onChange={(e) => setIntro(e.target.value)}
          rows={2}
          className="w-full px-3 py-2 rounded-lg border border-white/10 bg-white/[0.03] text-sm text-white resize-y"
        />

        <button
          type="button"
          onClick={handleSendEmail}
          disabled={sending || !emailConfig?.configured || !pack?.count}
          className="flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-ofa-600 to-ofa-500 text-white font-medium text-sm disabled:opacity-40"
        >
          {sending ? (
            <Loader2 className="w-5 h-5 animate-spin-slow" />
          ) : (
            <Mail className="w-5 h-5" />
          )}
          Envoyer l&apos;email ({pack?.count ?? 0} signaux)
        </button>
      </div>

      {emailLog.length > 0 && (
        <div className="rounded-xl border border-white/10 bg-white/[0.02] p-4">
          <h3 className="text-xs font-semibold text-slate-400 mb-2">Derniers envois</h3>
          <div className="space-y-1">
            {emailLog.slice(0, 5).map((log) => (
              <p key={log.id} className="text-xs text-slate-500">
                {new Date(log.sent_at).toLocaleString('fr-FR')} · {log.channel} ·{' '}
                {log.signal_count} signaux → {log.recipients}
                {log.status === 'error' && (
                  <span className="text-red-400"> · {log.error}</span>
                )}
              </p>
            ))}
          </div>
        </div>
      )}

      {pack && (
        <>
          <p className="text-sm text-slate-400">{pack.count} signal(s) pour {pack.channel}</p>
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="space-y-2 max-h-[400px] overflow-y-auto">
              {pack.signals.map((s) => (
                <div
                  key={s.ID}
                  className="p-3 rounded-lg border border-white/10 bg-white/[0.02]"
                >
                  <div className="flex gap-2 items-start">
                    <ScoreBadge score={s['Score /10']} />
                    <div>
                      <p className="text-sm text-white font-medium">{s.Titre}</p>
                      <p className="text-xs text-slate-500">{s.Catégorie}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
            <div className="rounded-xl border border-white/10 bg-black/20 p-4 max-h-[400px] overflow-y-auto">
              <pre className="text-xs text-slate-300 whitespace-pre-wrap font-sans">
                {pack.markdown}
              </pre>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
