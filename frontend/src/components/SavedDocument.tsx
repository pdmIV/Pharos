import { useState } from 'react'
import { api } from '../api'

export function SavedDocument({ policyId, versionId }: { policyId: string; versionId: string }) {
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  async function load() {
    if (text || loading) return
    setLoading(true); setError('')
    try { setText((await api.document(policyId, versionId)).normalized_text) }
    catch (e) { setError((e as Error).message) }
    finally { setLoading(false) }
  }
  return <details className="saved-document" onToggle={e => { if (e.currentTarget.open) load() }}>
    <summary>Read saved policy</summary>
    {loading && <p role="status">Loading saved wording...</p>}
    {error && <p role="alert">{error} <button className="text-button" onClick={load}>Try again</button></p>}
    {text && <div className="saved-wording">{text}</div>}
  </details>
}
