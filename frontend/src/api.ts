import type {
  DashboardData,
  DiffusionPack,
  DiffusionRecipient,
  EmailConfig,
  EmailLogEntry,
  HealthInfo,
  InboxArticle,
  Lens,
  MonitoringSource,
  PipelineResult,
  VeilleSignal,
} from './types'

async function apiFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  return fetch(input, { credentials: 'include', ...init })
}

export interface AuthStatus {
  auth_enabled: boolean
  whitelist_count: number
}

export interface AuthUser {
  email: string
  auth_enabled: boolean
}

export async function fetchAuthStatus(): Promise<AuthStatus> {
  const res = await apiFetch('/api/auth/status')
  if (!res.ok) throw new Error('Erreur auth')
  return res.json()
}

export async function fetchAuthMe(): Promise<AuthUser | null> {
  const res = await apiFetch('/api/auth/me')
  if (res.status === 401) return null
  if (!res.ok) throw new Error('Erreur session')
  return res.json()
}

export async function login(email: string, password: string): Promise<AuthUser> {
  const res = await apiFetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Connexion refusée')
  }
  return res.json()
}

export async function logout(): Promise<void> {
  await apiFetch('/api/auth/logout', { method: 'POST' })
}

export async function checkHealth(): Promise<HealthInfo | null> {
  try {
    const res = await apiFetch('/api/health')
    if (!res.ok) return null
    return res.json()
  } catch {
    return null
  }
}

export async function fetchDashboard(): Promise<DashboardData> {
  const res = await apiFetch('/api/dashboard')
  if (!res.ok) throw new Error('Erreur dashboard')
  return res.json()
}

export async function runPipeline(mode: 'ai' | 'offline' = 'offline'): Promise<PipelineResult> {
  const res = await apiFetch('/api/pipeline/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mode }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Erreur pipeline')
  }
  return res.json()
}

// Lenses
export async function fetchLenses(): Promise<Lens[]> {
  const res = await apiFetch('/api/lenses')
  if (!res.ok) throw new Error('Erreur lentilles')
  const data = await res.json()
  return data.lenses
}

export async function createLens(
  name: string,
  keywords: string[],
  categories: string[] = [],
  minScore = 5,
): Promise<Lens> {
  const res = await apiFetch('/api/lenses', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, keywords, categories, min_score: minScore }),
  })
  if (!res.ok) throw new Error('Erreur création lentille')
  return res.json()
}

export async function deleteLens(id: number): Promise<void> {
  const res = await apiFetch(`/api/lenses/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error('Erreur suppression')
}

// Sources
export async function fetchSources(): Promise<MonitoringSource[]> {
  const res = await apiFetch('/api/sources')
  if (!res.ok) throw new Error('Erreur sources')
  const data = await res.json()
  return data.sources
}

export async function createSource(
  name: string,
  sourceType: MonitoringSource['source_type'],
  url: string,
  lensId?: number | null,
): Promise<MonitoringSource> {
  const res = await apiFetch('/api/sources', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, source_type: sourceType, url, lens_id: lensId ?? null }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Erreur création source')
  }
  return res.json()
}

export async function deleteSource(id: number): Promise<void> {
  const res = await apiFetch(`/api/sources/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error('Erreur suppression')
}

export async function fetchSourceNow(id: number): Promise<{ fetched: number; ingested: number }> {
  const res = await apiFetch(`/api/sources/${id}/fetch`, { method: 'POST' })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Erreur fetch')
  }
  return res.json()
}

// Inbox
export async function fetchInbox(status = 'new'): Promise<InboxArticle[]> {
  const res = await apiFetch(`/api/inbox?status=${status}`)
  if (!res.ok) throw new Error('Erreur inbox')
  const data = await res.json()
  return data.items
}

export async function skipInboxItem(id: number): Promise<void> {
  const res = await apiFetch(`/api/inbox/${id}/skip`, { method: 'POST' })
  if (!res.ok) throw new Error('Erreur skip')
}

// Veille base
export async function fetchVeille(params?: {
  diffusion?: string
  category?: string
  min_score?: number
  search?: string
}): Promise<{ signals: VeilleSignal[]; stats: DashboardData['veille'] }> {
  const q = new URLSearchParams()
  if (params?.diffusion) q.set('diffusion', params.diffusion)
  if (params?.category) q.set('category', params.category)
  if (params?.min_score) q.set('min_score', String(params.min_score))
  if (params?.search) q.set('search', params.search)
  const res = await apiFetch(`/api/veille?${q}`)
  if (!res.ok) throw new Error('Erreur base veille')
  return res.json()
}

export async function updateVeilleSignal(id: number, signal: VeilleSignal): Promise<VeilleSignal> {
  const res = await apiFetch(`/api/veille/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ signal }),
  })
  if (!res.ok) throw new Error('Erreur mise à jour')
  return res.json()
}

export async function deleteVeilleSignal(id: number): Promise<void> {
  const res = await apiFetch(`/api/veille/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error('Erreur suppression')
}

export async function exportVeilleExcel(): Promise<Blob> {
  const res = await apiFetch('/api/veille/export')
  if (!res.ok) throw new Error('Erreur export')
  return res.blob()
}

export async function importVeilleReference(): Promise<{ imported: number }> {
  const res = await apiFetch('/api/veille/import-reference', { method: 'POST' })
  if (!res.ok) throw new Error('Erreur import')
  return res.json()
}

export async function fetchColumns() {
  const res = await apiFetch('/api/columns')
  if (!res.ok) throw new Error('Erreur config')
  return res.json()
}

// Diffusion
export async function fetchDiffusionChannels(): Promise<string[]> {
  const res = await apiFetch('/api/diffusion/channels')
  if (!res.ok) throw new Error('Erreur canaux')
  const data = await res.json()
  return data.channels
}

export async function fetchDiffusionPack(channel: string, minScore = 0): Promise<DiffusionPack> {
  const res = await apiFetch(`/api/diffusion/${encodeURIComponent(channel)}?min_score=${minScore}`)
  if (!res.ok) throw new Error('Erreur pack diffusion')
  return res.json()
}

export async function markDiffused(signalIds: number[], channel: string): Promise<void> {
  const res = await apiFetch('/api/diffusion/mark', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ signal_ids: signalIds, channel }),
  })
  if (!res.ok) throw new Error('Erreur marquage')
}

export async function fetchEmailConfig(): Promise<EmailConfig> {
  const res = await apiFetch('/api/diffusion/email/config')
  if (!res.ok) throw new Error('Erreur config email')
  return res.json()
}

export async function fetchRecipients(channel?: string): Promise<DiffusionRecipient[]> {
  const q = channel ? `?channel=${encodeURIComponent(channel)}` : ''
  const res = await apiFetch(`/api/diffusion/recipients${q}`)
  if (!res.ok) throw new Error('Erreur destinataires')
  const data = await res.json()
  return data.recipients
}

export async function createRecipient(
  channel: string,
  email: string,
  name?: string,
): Promise<DiffusionRecipient> {
  const res = await apiFetch('/api/diffusion/recipients', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ channel, email, name }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Erreur ajout destinataire')
  }
  return res.json()
}

export async function deleteRecipient(id: number): Promise<void> {
  const res = await apiFetch(`/api/diffusion/recipients/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error('Erreur suppression')
}

export async function sendDiffusionEmail(params: {
  channel: string
  to?: string[]
  cc?: string[]
  subject?: string
  intro?: string
  min_score?: number
  mark_diffused?: boolean
  use_saved_recipients?: boolean
}): Promise<{ ok: boolean; recipients: string[]; subject: string; signal_count: number }> {
  const res = await apiFetch('/api/diffusion/send', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      channel: params.channel,
      to: params.to ?? [],
      cc: params.cc ?? [],
      subject: params.subject,
      intro: params.intro,
      min_score: params.min_score ?? 0,
      mark_diffused: params.mark_diffused ?? true,
      use_saved_recipients: params.use_saved_recipients ?? true,
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Erreur envoi email')
  }
  return res.json()
}

export async function fetchEmailLog(): Promise<EmailLogEntry[]> {
  const res = await apiFetch('/api/diffusion/email/log')
  if (!res.ok) throw new Error('Erreur historique emails')
  const data = await res.json()
  return data.log
}
