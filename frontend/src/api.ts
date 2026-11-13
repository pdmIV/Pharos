import type { Health, ModelSettings, ModelSettingsUpdate, Policy, Report, Version } from './types'

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, body === undefined ? undefined : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  let data
  try { data = await response.json() } catch { throw new Error('The backend returned an unreadable response. Check that FastAPI is running.') }
  if (!response.ok) throw new Error(data.error?.message || `Request failed (${response.status}).`)
  return data as T
}
export const api = {
  policies: () => request<Policy[]>('/policies'),
  health: () => request<Health>('/health'),
  modelSettings: () => request<ModelSettings>('/settings/llm'),
  saveModelSettings: (settings: ModelSettingsUpdate) => request<ModelSettings>('/settings/llm', settings),
  recent: () => request<Report[]>('/changes'),
  versions: (id: string) => request<Version[]>(`/policies/${encodeURIComponent(id)}/versions`),
  replay: (policy_id: string, old_version_id: string, new_version_id: string) => request<Report>('/replay', { policy_id, old_version_id, new_version_id, analysis_mode: 'deterministic' }),
  analyze: (replay_id: string) => request<Report>('/analysis', { replay_id }),
}
