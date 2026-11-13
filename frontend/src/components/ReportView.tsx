import { useState } from 'react'
import { Download, ExternalLink, Search, Sparkles } from 'lucide-react'
import type { Health, Report } from '../types'
import { ChangeCard, label } from './ChangeCard'
import { topics } from '../topics'

export function date(value: string | null) { return value ? new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' }) : 'Date unavailable' }
function exportReport(report: Report) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a'); link.href = url; link.download = `policy-report-${report.id}.json`; link.click(); URL.revokeObjectURL(url)
}

export function ReportView({ report, health, analyzing, onAnalyze, onOpenSettings }: { report: Report; health: Health | null; analyzing: boolean; onAnalyze: () => void; onOpenSettings: () => void }) {
  const [search, setSearch] = useState('')
  const [type, setType] = useState('all')
  const [category, setCategory] = useState('all')
  const [sort, setSort] = useState('document')
  const analysisFor = (id: string) => report.analyses.find(a => a.change_id === id)
  const categories = [...new Set(report.changes.flatMap(c => topics(c, analysisFor(c.change_id))))].sort((a, b) => label(a).localeCompare(label(b)))
  const impact = (id: string) => {
    const a = analysisFor(id)
    return a?.status === 'valid' && a.result ? ({ high: 4, medium: 3, low: 2, informational: 1 }[a.result.severity] || 0) : 0
  }
  const visible = report.changes.filter(c => {
    const a = analysisFor(c.change_id)
    const tags = topics(c, a)
    return (type === 'all' || c.change_type === type) && (category === 'all' || (category === 'uncategorized' ? !tags.length : tags.includes(category)))
      && `${c.old_text || ''} ${c.new_text || ''} ${tags.map(label).join(' ')} ${a?.status === 'valid' ? `${a.result?.summary || ''} ${a.result?.user_impact || ''}` : ''}`.toLowerCase().includes(search.toLowerCase())
  }).sort((a, b) => sort === 'impact' ? impact(b.change_id) - impact(a.change_id) : sort === 'category' ? (topics(a, analysisFor(a.change_id)).map(label).sort()[0] || 'Uncategorized').localeCompare(topics(b, analysisFor(b.change_id)).map(label).sort()[0] || 'Uncategorized') : 0)
  const valid = report.analyses.filter(a => a.status === 'valid').length
  const sourceLabel = report.policy.provenance === 'real_archive' ? 'real archived documents' : report.policy.provenance === 'live_website' ? 'saved website snapshots' : 'demonstration data'
  return <section className="report" aria-label="Comparison report">
    <div className="report-title">
      <div><p className="report-policy">{report.policy.service_name}, {report.policy.policy_type}</p><h2>{report.changes.length ? `${report.changes.length} textual ${report.changes.length === 1 ? 'change' : 'changes'} found` : 'No textual changes found'}</h2></div>
      <div className="actions"><button className="button primary" disabled={!health?.ai_configured || analyzing || !report.changes.length} onClick={onAnalyze}><Sparkles size={18} aria-hidden="true"/>{analyzing ? 'Analyzing…' : 'Explain changes'}</button><button className="button secondary" onClick={() => exportReport(report)}><Download size={18} aria-hidden="true"/> Export report</button></div>
    </div>
    {!health?.ai_configured && <p className="notice">AI explanations are off. <button className="text-button" onClick={onOpenSettings}>Open Settings</button> to connect a model.</p>}
    <dl className="version-strip">
      {[report.old_version, report.new_version].map((v, i) => <div key={i}><dt>{i ? 'Updated version' : 'Previous version'}</dt><dd>{date(v.timestamp)}</dd><code>{v.version_id.slice(0, 10)}</code>{v.raw_url && <a href={v.raw_url} target="_blank" rel="noreferrer">Full document <ExternalLink size={14} aria-hidden="true"/></a>}</div>)}
      <div><dt>AI explanations</dt><dd>{valid ? `${valid} with checked quotes` : 'None yet'}</dd><span className="muted small">Quotes are checked against the source. The explanation can still be mistaken.</span></div>
    </dl>
    {report.errors.map(e => <p className="notice warning" key={e} role="status">{e}</p>)}
    {!!report.changes.length && <div className="filter-row">
      <label className="search"><Search size={18} aria-hidden="true"/><input type="search" aria-label="Search changes" placeholder="Search wording or topics" value={search} onChange={e => setSearch(e.target.value)}/></label>
      <select aria-label="Filter change type" value={type} onChange={e => setType(e.target.value)}><option value="all">All changes</option><option value="added">Added</option><option value="removed">Removed</option><option value="modified">Modified</option></select>
      <select aria-label="Filter by category" value={category} onChange={e => setCategory(e.target.value)}><option value="all">All categories</option>{categories.map(c => <option key={c} value={c}>{label(c)}</option>)}<option value="uncategorized">Uncategorized</option></select>
      <select aria-label="Sort changes" value={sort} onChange={e => setSort(e.target.value)}><option value="document">Document order</option><option value="category">Category A–Z</option><option value="impact">Estimated impact first</option></select>
      <span className="muted small filter-count">{visible.length} of {report.changes.length}</span>
    </div>}
    {sort === 'impact' && <p className="small muted">Impact is an AI estimate. Changes without an explanation appear last and may still matter to you.</p>}
    <div className="change-list">{visible.map((change, i) => <ChangeCard key={change.change_id} change={change} analysis={analysisFor(change.change_id)} report={report} index={i}/>)}</div>
    {!!report.changes.length && !visible.length && <div className="empty">No changes match these filters.</div>}
    {!report.changes.length && <div className="empty">The policy text is unchanged after cleanup. No AI request was made.</div>}
    <p className="footnote">Source: {sourceLabel}. Categories use keyword matching and, when available, AI suggestions. Explain changes sends changed excerpts to your chosen AI provider. Impact labels are estimates to help you decide what to read first.</p>
  </section>
}
