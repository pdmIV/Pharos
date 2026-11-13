import { useState } from 'react'
import { api } from '../api'
import type { ArchiveCatalog, ArchiveDocument, DocumentImportRequest, DocumentImportResult } from '../types'

const documentKey = (document: ArchiveDocument) => `${document.collection_id}:${document.path}`

export function AddDocumentsView({ onImported, onOpenPolicy }: { onImported: (result: DocumentImportResult) => void; onOpenPolicy: (id: string) => void }) {
  const [mode, setMode] = useState<'archive' | 'web'>('archive')
  const [catalog, setCatalog] = useState<ArchiveCatalog>({ collections: [], documents: [], errors: [] })
  const [collection, setCollection] = useState('all')
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [search, setSearch] = useState('')
  const [path, setPath] = useState('')
  const [limit, setLimit] = useState(2)
  const [service, setService] = useState('')
  const [policyType, setPolicyType] = useState('Privacy Policy')
  const [url, setUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<DocumentImportResult | null>(null)

  // Load the online catalog only when the reader explicitly asks for it.
  async function loadCatalog() {
    setLoading(true); setError('')
    try {
      const next = await api.archiveDocuments()
      setCatalog(next); setLoaded(true)
      if (collection !== 'all' && !next.collections.some(c => c.id === collection)) setCollection('all')
    }
    catch (e) { setError((e as Error).message) }
    finally { setLoading(false) }
  }
  const visible = catalog.documents.filter(d => (collection === 'all' || d.collection_id === collection) && `${d.service_name} ${d.policy_type}`.toLowerCase().includes(search.toLowerCase()))
  const selectedDocument = visible.find(d => documentKey(d) === path) || visible[0]
  const collectionErrors = catalog.errors.filter(e => collection === 'all' || e.collection_id === collection)

  async function acquire(body: DocumentImportRequest) {
    setBusy(true); setError(''); setResult(null)
    try {
      const saved = await api.importDocument(body)
      onImported(saved)
      setResult(saved)
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  return <section className="acquisition" aria-label="Add policy documents">
    <div className="actions acquisition-tabs" aria-label="Document source">
      <button className={`button ${mode === 'archive' ? 'primary' : 'secondary'}`} aria-pressed={mode === 'archive'} disabled={busy} onClick={() => { setMode('archive'); setError(''); setResult(null) }}>Browse historical policies</button>
      <button className={`button ${mode === 'web' ? 'primary' : 'secondary'}`} aria-pressed={mode === 'web'} disabled={busy} onClick={() => { setMode('web'); setError(''); setResult(null) }}>Add a policy URL</button>
    </div>
    {error && <p className="notice error" role="alert">{error}</p>}
    {result && <div className="notice" role="status"><strong>{result.policy.service_name}: </strong>{result.message}<div className="actions"><button className="text-button" onClick={() => onOpenPolicy(result.policy.policy_id)}>{result.total_versions >= 2 ? 'Compare saved versions' : 'View saved policy'}</button></div></div>}
    {mode === 'archive' ? <div className="panel">
      <h2>Find policies from other services</h2>
      <p className="muted">Browse Open Terms Archive's collections of services across industries, languages, and regions. Save recent historical versions so you can compare changes right away.</p>
      <button className="button secondary" disabled={loading || busy} onClick={loadCatalog}>{loading ? 'Loading collections and documents...' : loaded ? 'Reload available documents' : 'Load available documents'}</button>
      {loaded && <form onSubmit={e => { e.preventDefault(); if (selectedDocument) acquire({ source: 'archive', collection_id: selectedDocument.collection_id, archive_path: selectedDocument.path, version_limit: limit }) }}>
        <div className="form-grid">
          <label>Collection<select value={collection} disabled={busy || loading} onChange={e => setCollection(e.target.value)}><option value="all">All collections</option>{catalog.collections.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          <label>Find a service or document<input type="search" value={search} disabled={busy || loading} onChange={e => setSearch(e.target.value)} placeholder="Search services or policy names"/></label>
          <label>Versions to save<select value={limit} disabled={busy || loading} onChange={e => setLimit(Number(e.target.value))}>{[2, 5, 10].map(n => <option key={n} value={n}>Up to {n} most recent versions</option>)}</select></label>
          <label className="full-width">Available documents<select value={selectedDocument ? documentKey(selectedDocument) : ''} disabled={busy || loading || !visible.length} onChange={e => setPath(e.target.value)}>{visible.map(d => <option key={documentKey(d)} value={documentKey(d)}>{d.service_name} - {d.policy_type} ({d.collection_name})</option>)}</select></label>
        </div>
        {collectionErrors.length > 0 && <div className="notice warning" role="status"><p>Some collections could not be loaded. Other available documents can still be saved. Reload to try again.</p><ul>{collectionErrors.map(e => <li key={e.collection_id}>{e.collection_name}: {e.message}</li>)}</ul></div>}
        {!visible.length && <p className="muted" role="status">No available documents match this collection and search. Try a different collection or search term.</p>}
        <p className="muted small">{visible.length} documents match across {collection === 'all' ? catalog.collections.length : 1} {collection === 'all' && catalog.collections.length !== 1 ? 'collections' : 'collection'}. Some documents may have only one saved version in the archive.</p>
        <div className="form-footer"><span className="muted">Downloads documents from the archive. No AI is used.</span><button className="button primary" disabled={busy || loading || !selectedDocument}>{busy ? 'Saving historical versions...' : 'Save historical versions'}</button></div>
      </form>}
    </div> : <form className="panel" onSubmit={e => { e.preventDefault(); acquire({ source: 'web', source_url: url, service_name: service, policy_type: policyType }) }}>
      <h2>Save a policy from any service</h2>
      <p className="muted">Paste the public page for a privacy policy or terms of service. This saves the current wording. Check the same source again later to build a history.</p>
      <div className="form-grid">
        <label>Service name<input required maxLength={120} value={service} disabled={busy} onChange={e => setService(e.target.value)} placeholder="Name of the app or company"/></label>
        <label>Document type<select value={policyType} disabled={busy} onChange={e => setPolicyType(e.target.value)}><option>Privacy Policy</option><option>Terms of Service</option><option>Cookie Policy</option><option>Other Policy</option></select></label>
        <label className="full-width">Policy URL<input required type="url" maxLength={2000} value={url} disabled={busy} onChange={e => setUrl(e.target.value)} placeholder="https://example.com/privacy"/></label>
      </div>
      <p className="muted small">Use the final public HTTPS page address. Pages that need a login, rely on JavaScript, or contain a PDF may not be supported.</p>
      <div className="form-footer"><span className="muted">Downloads this page only. No AI is used.</span><button className="button primary" disabled={busy || !service.trim() || !url.trim()}>{busy ? 'Saving policy...' : 'Save policy'}</button></div>
    </form>}
  </section>
}
