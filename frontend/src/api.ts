import type { Aspect } from './config'

export type Model = {
  id: string
  label: string
  default_steps: number
  min_steps: number
  max_steps: number
  supports_seed: boolean
  is_default: boolean
  est_paid_cost_usd: number | null
  free_runs_left: number | null
}

export type GenerateInput = {
  prompt: string
  aspect: Aspect
  model: string
  seed?: number
  steps?: number
  enhance: boolean
}

export type Generation = Omit<Required<GenerateInput>, 'seed'> & {
  seed: number | null
  id: string
  image_url: string
  created_at: string
  prompt_used: string
  latency_ms: number
  est_cost_usd: number
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The request failed. Try again.')
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

export function generate(input: GenerateInput) {
  return api<Generation>('/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export type HistoryPage = {
  items: Generation[]
  has_more: boolean
}

export function getHistory(page: number, signal: AbortSignal) {
  return api<HistoryPage>(`/history?page=${page}`, { signal })
}

export function deleteGeneration(id: string) {
  return api<void>(`/history/${id}`, { method: 'DELETE' })
}
