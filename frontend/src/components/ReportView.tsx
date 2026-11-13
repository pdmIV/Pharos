import { useState } from 'react'
import { Download, ExternalLink, Search, Sparkles } from 'lucide-react'
import type { Health, Report } from '../types'
import { ChangeCard, label } from './ChangeCard'

export function date(value: string | null) { return value ? new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' }) : 'Date unavailable' }
function exportReport(report: Report) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a'); link.href = url; link.download = `policy-report-${report.id}.json`; link.click(); URL.revokeObjectURL(url)
}

export function ReportView({ report, health, analyzing, onAnalyze, onOpenSettings }: { report: Report; health: Health | null; analyzing: boolean; onAnalyze: () => void; onOpenSettings: () => void }) {
  const [search, setSearch] = useState('')
  const [type, setType] = useState('all')
  const visible = report.changes.filter(c => (type === 'all' || c.change_type === type) && `${c.old_text} ${c.new_text} ${c.categories.map(label).join(' ')}`.toLowerCase().includes(search.toLowerCase()))
  const valid = report.analyses.filter(a => a.status === 'valid').length
  const sourceLabel = report.policy.provenance === 'real_archive' ? 'real archived documents' : report.policy.provenance === 'live_website' ? 'saved website snapshots' : 'demonstration data'
  return <section className="report" aria-label="Comparison report">
    <div className="report-title">
      <div><p className="report-policy">{report.policy.service_name}, {report.policy.policy_type}</p><h2>{report.changes.length ? `${report.changes.length} textual ${report.changes.length === 1 ? 'change' : 'changes'} found` : 'No textual changes found'}</h2></div>
      <div className="actions"><button className="button primary" disabled={!health?.ai_configured || analyzing || !report.changes.length} onClick={onAnalyze}><Sparkles size={18} aria-hidden="true"/>{analyzing ? 'Analyzing…' : 'Generate AI interpretation'}</button><button className="button secondary" onClick={() => exportReport(report)}><Download size={18} aria-hidden="true"/> Export JSON</button></div>
    </div>
    {!health?.ai_configured && <p className="notice">AI explanations are off. <button className="text-button" onClick={onOpenSettings}>Open Settings</button> to connect a model.</p>}
    <dl className="version-strip">
      {[report.old_version, report.new_version].map((v, i) => <div key={i}><dt>{i ? 'Updated version' : 'Previous version'}</dt><dd>{date(v.timestamp)}</dd><code>{v.version_id.slice(0, 10)}</code>{v.raw_url && <a href={v.raw_url} target="_blank" rel="noreferrer">Full document <ExternalLink size={14} aria-hidden="true"/></a>}</div>)}
      <div><dt>AI explanations</dt><dd>{valid ? `${valid} validated` : 'None yet'}</dd><span className="muted small">AI claims still need a human check.</span></div>
    </dl>
    {report.errors.map(e => <p className="notice warning" key={e} role="status">{e}</p>)}
    {!!report.changes.length && <div className="filter-row">
      <label className="search"><Search size={18} aria-hidden="true"/><input type="search" aria-label="Search changes" placeholder="Search wording or topics" value={search} onChange={e => setSearch(e.target.value)}/></label>
      <select aria-label="Filter change type" value={type} onChange={e => setType(e.target.value)}><option value="all">All changes</option><option value="added">Added</option><option value="removed">Removed</option><option value="modified">Modified</option></select>
      <span className="muted small filter-count">{visible.length} of {report.changes.length}</span>
    </div>}
    <div className="change-list">{visible.map((change, i) => <ChangeCard key={change.change_id} change={change} analysis={report.analyses.find(a => a.change_id === change.change_id)} report={report} index={i}/>)}</div>
    {!!report.changes.length && !visible.length && <div className="empty">No changes match these filters.</div>}
    {!report.changes.length && <div className="empty">The policy text is unchanged after cleanup. No AI request was made.</div>}
    <p className="footnote">Source: {sourceLabel}. Highlights show exact text changes. Topic labels come from keyword matching; relevance and implications are AI estimates.</p>
  </section>
}
