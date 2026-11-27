export type Mode = 'generate' | 'caption'

export type Baker = {
  id: string
  name: string
  model: string
  color: string
  modes: Mode[]
}

export type Bake = {
  id: string
  baker: string
  contestant_id?: string | null
  model?: string | null
  output: string | null
  latency_ms?: number | null
  est_cost_usd?: number | null
  error: string | null
}

export type Round = {
  id: string
  mode: Mode
  input_text: string | null
  results: Bake[]
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init)
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The kitchen hit a snag. Please try again.')
  }
  return response.json()
}

export function json(data: unknown): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }
}
