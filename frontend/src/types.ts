export interface VeilleSignal {
  ID?: number
  'Date publication'?: string
  'Précision date'?: string
  'Dans fenêtre 30j'?: string
  'Actualité chaude'?: string
  'Type source'?: string
  Catégorie?: string
  Titre?: string
  Source?: string
  URL?: string
  Résumé?: string
  "Pourquoi c'est important"?: string
  'Impact OFA'?: string
  Persona?: string
  'Opportunité OFA'?: string
  'Score /10'?: number
  Diffusion?: string
  'Mots-clés'?: string
  _rejection_reason?: string
  _diffused?: string[]
}

export type AnalysisMode = 'ai' | 'offline' | 'manual'

export type Step =
  | 'dashboard'
  | 'sources'
  | 'lenses'
  | 'inbox'
  | 'veille'
  | 'diffusion'

export interface Lens {
  id: number
  name: string
  keywords: string[]
  categories: string[]
  min_score: number
  enabled: number
  created_at: string
}

export interface MonitoringSource {
  id: number
  name: string
  source_type: 'rss' | 'google_alerts' | 'web' | 'linkedin'
  url: string
  lens_id: number | null
  lens_name?: string
  enabled: number
  last_fetched_at: string | null
  inbox_count?: number
  created_at: string
}

export interface InboxArticle {
  id: number
  source_id: number | null
  lens_id: number | null
  title: string
  url: string | null
  source_name: string | null
  published_at: string | null
  content: string | null
  summary: string | null
  source_type: string
  status: string
  monitoring_source_name?: string
  lens_name?: string
  fetched_at: string
}

export interface DashboardData {
  veille: {
    total: number
    codir: number
    by_diffusion: Record<string, number>
    by_category: Record<string, number>
  }
  inbox: Record<string, number>
  sources: number
  lenses: number
  last_pipeline: {
    id: number
    started_at: string
    finished_at: string | null
    sources_fetched: number
    articles_ingested: number
    signals_qualified: number
    signals_added: number
    errors: string[]
  } | null
}

export interface DiffusionPack {
  channel: string
  count: number
  signals: VeilleSignal[]
  markdown: string
}

export interface DiffusionRecipient {
  id: number
  channel: string
  email: string
  name: string | null
  created_at: string
}

export interface EmailConfig {
  configured: boolean
  from_email: string | null
  host: string | null
}

export interface EmailLogEntry {
  id: number
  channel: string
  recipients: string
  subject: string
  signal_count: number
  sent_at: string
  status: string
  error: string | null
}

export interface ColumnConfig {
  columns: string[]
  categories: string[]
  source_types: string[]
  impact_levels: string[]
  personas: string[]
  opportunities: string[]
  diffusion: string[]
  competitors: string[]
  date_precision: string[]
}

export interface HealthInfo {
  status: string
  service: string
  ai_available: boolean
  auth_enabled?: boolean
}

export interface PipelineResult {
  run_id: number
  sources_fetched: number
  articles_ingested: number
  signals_qualified: number
  signals_added: number
  errors: string[]
}
