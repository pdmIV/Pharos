import { useEffect, useState } from 'react'
import { Check, ExternalLink, KeyRound, Save, ShieldCheck, SlidersHorizontal } from 'lucide-react'
import { api } from '../api'
import type { ModelSettings } from '../types'
import './settings.css'

const OPENAI_ENDPOINT = 'https://api.openai.com/v1/chat/completions'

export function SettingsView({ onSaved }: { onSaved: (settings: ModelSettings) => void }) {
  const [saved, setSaved] = useState<ModelSettings | null>(null)
  const [enabled, setEnabled] = useState(false)
  const [model, setModel] = useState('')
  const [endpoint, setEndpoint] = useState(OPENAI_ENDPOINT)
  const [apiKey, setApiKey] = useState('')
  const [clearKey, setClearKey] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let alive = true
    setLoading(true); setError('')
    api.modelSettings().then(settings => {
      if (alive) { setSaved(settings); setEnabled(settings.enabled); setModel(settings.model); setEndpoint(settings.endpoint || OPENAI_ENDPOINT) }
    }).catch(e => { if (alive) setError((e as Error).message) }).finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
  }, [reload])

  async function save(event: React.FormEvent) {
    event.preventDefault(); setSaving(true); setError(''); setSuccess(false)
    try {
      const settings = await api.saveModelSettings({ enabled, model: model.trim(), endpoint: endpoint.trim(), ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}), clear_api_key: clearKey })
      setSaved(settings); setEnabled(settings.enabled); setModel(settings.model); setEndpoint(settings.endpoint || OPENAI_ENDPOINT)
      setApiKey(''); setClearKey(false); setSuccess(true); onSaved(settings)
    } catch (e) { setError((e as Error).message) }
    finally { setSaving(false) }
  }

  if (loading) return <div className="empty" role="status">Loading model settings…</div>
  if (!saved) return <div className="notice error" role="alert">{error || 'Could not load settings.'}<button className="text-button" onClick={() => setReload(n => n + 1)}>Try again</button></div>

  return <section className="settings-layout" aria-label="Model settings">
    <form className="settings-panel" onSubmit={save} onChange={() => setSuccess(false)}>
      <div className="panel-heading"><span className="panel-icon" aria-hidden="true"><SlidersHorizontal size={20}/></span><div><h2>AI connection</h2><p className="muted small">OpenAI or a compatible Chat Completions provider.</p></div></div>
      <div className="settings-toggle"><div><strong>Enable AI interpretation</strong><p>Generate explanations when you request them on a change report.</p></div><input type="checkbox" role="switch" aria-label="Enable AI interpretation" checked={enabled} disabled={saving} onChange={e => setEnabled(e.target.checked)}/></div>
      <div className="settings-fields"><label htmlFor="model-id">Model ID</label><input id="model-id" value={model} maxLength={200} placeholder="Enter your model ID" autoComplete="off" spellCheck={false} required={enabled} disabled={saving} aria-describedby="model-help" onChange={e => setModel(e.target.value)}/><p id="model-help" className="field-help">Use a model available to your API project that supports JSON Chat Completions. <a href="https://developers.openai.com/api/docs/models" target="_blank" rel="noreferrer">Model catalog <ExternalLink size={11}/></a></p>
      <label htmlFor="api-key">API key <span className="field-label-note">{saved.api_key_configured ? 'A key is already stored' : 'No key stored'}</span></label><div className="key-input"><KeyRound size={16}/><input id="api-key" type="password" autoComplete="new-password" spellCheck={false} maxLength={1000} value={apiKey} placeholder={saved.api_key_configured ? 'Leave blank to keep the current key' : 'Paste your API key'} disabled={saving || clearKey} aria-describedby="key-help" onChange={e => setApiKey(e.target.value)}/></div><p id="key-help" className="field-help">Your key is sent only to this local backend and the configured provider. It is never returned to the browser or stored in browser storage. <a href="https://platform.openai.com/api-keys" target="_blank" rel="noreferrer">Create an OpenAI key <ExternalLink size={11}/></a></p>
      {saved.api_key_configured && <label className="clear-key"><input type="checkbox" checked={clearKey} disabled={saving} onChange={e => { setClearKey(e.target.checked); setApiKey('') }}/>Remove the stored key when saving</label>}
      </div>
      <details className="connection-details"><summary>Advanced connection settings</summary><div className="settings-fields"><label htmlFor="api-endpoint">API endpoint</label><input id="api-endpoint" type="url" value={endpoint} maxLength={2000} required={enabled} disabled={saving} aria-describedby="endpoint-help" onChange={e => setEndpoint(e.target.value)}/><p id="endpoint-help" className="field-help">OpenAI's default endpoint is filled in. Use a compatible HTTPS endpoint or a local server if needed. When changing API hosts, replace or remove the stored key.</p></div></details>
      {error && <div className="notice error" role="alert">{error}</div>}
      {success && <div className="notice settings-success" role="status"><Check size={16}/>Settings saved. Changes apply immediately.</div>}
      <div className="form-footer"><span className="small muted">Saving does not send a model request.</span><button className="button primary" type="submit" disabled={saving}><Save size={16}/>{saving ? 'Saving…' : 'Save settings'}</button></div>
    </form>
    <aside className="settings-guide"><div className="settings-status"><span className="settings-status-label">Saved configuration</span><strong>{saved.ready ? 'Ready for interpretation' : saved.enabled ? 'Connection incomplete' : 'AI is disabled'}</strong><p>{saved.ready ? 'Open a change report and select Generate AI interpretation.' : 'Add your model and connection details, then enable AI when you are ready.'}</p><span className="small muted">Configuration status does not verify model access or key validity.</span></div><div className="source-note"><ShieldCheck size={18}/><div><strong>Stored on this computer</strong><p>Settings persist across restarts in a private local file. Your key is saved as plaintext on the backend; keep this workspace private.</p></div></div><p className="small muted">Saved preferences override the backend’s environment defaults. Requests already in progress finish using their original model settings.</p><p className="small muted">Interpretation sends the changed policy excerpts to your provider and may incur API charges. Exact text comparison remains available with AI disabled.</p></aside>
  </section>
}
