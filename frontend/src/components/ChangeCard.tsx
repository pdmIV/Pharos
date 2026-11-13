import { diffWords } from 'diff'
import type { Analysis, Change, Report } from '../types'
import { ChevronDown, FileText, Sparkles } from 'lucide-react'
import { direction, label, relevance, topics } from '../topics'

export { label } from '../topics'

export function HighlightedText({ oldText, newText, side }: { oldText: string | null; newText: string | null; side: 'old' | 'new' }) {
  if (!(side === 'old' ? oldText : newText)) return <span className="muted">No clause in this version.</span>
  return <>{diffWords(oldText || '', newText || '').filter(part => side === 'old' ? !part.added : !part.removed).map((part, i) => part.added || part.removed ? <mark key={i} className={side === 'old' ? 'removed' : 'added'}>{part.value}</mark> : <span key={i}>{part.value}</span>)}</>
}

/** One paragraph with deletions struck through and insertions underlined, like a legal redline. */
export function RedlineText({ oldText, newText }: { oldText: string | null; newText: string | null }) {
  return <>{diffWords(oldText || '', newText || '').map((part, i) => part.removed ? <del key={i}>{part.value}</del> : part.added ? <ins key={i}>{part.value}</ins> : <span key={i}>{part.value}</span>)}</>
}

const CHANGE_TYPE = { added: 'New wording', removed: 'Removed wording', modified: 'Updated wording' } as const

export function ChangeCard({ change, analysis, report, index }: { change: Change; analysis?: Analysis; report: Report; index: number }) {
  const result = analysis?.status === 'valid' ? analysis.result : null
  const categories = topics(change, analysis)
  const section = label((change.new_section_id || change.old_section_id || 'Clause').replace(/-\d+$/, '').replaceAll('-', ' '))
  return <article className="change-card">
    <div className="change-heading">
      <span className="change-number" aria-hidden="true">{index + 1}</span>
      <div className="grow"><p className="change-type">{CHANGE_TYPE[change.change_type]}</p><h3>{result?.summary || section}</h3></div>
      <span className={`badge severity-${result?.severity || 'none'}`}>{result ? relevance[result.severity] : 'Not yet explained'}</span>
    </div>
    <div className="tags">{categories.length ? categories.map(c => <span className="tag" key={c}>{label(c)}</span>) : <span className="muted small">No category identified yet</span>}</div>
    {result ? <div className="interpretation">
      <p className="interpretation-label"><Sparkles size={16} aria-hidden="true"/> AI explanation, {result.confidence} confidence</p>
      <p><strong>What this could mean for you</strong></p><p>{result.user_impact}</p>
      <p className="small muted">{direction[result.change_direction]}.{result.needs_human_review && ' Take a closer look at the wording before deciding what it means for you.'}</p>
    </div> : <div className="interpretation neutral"><FileText size={18} aria-hidden="true"/><span>{analysis ? 'Explanation unavailable. You can still read the exact wording below.' : 'The wording changed. Choose Explain changes for a plain-language explanation.'}</span></div>}
    <details className="evidence" open={index === 0}>
      <summary><span>Read the original wording</span><ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="clause-grid">
        <div className="clause old-clause"><div className="clause-label">Previous wording <code>{report.old_version.version_id.slice(0, 7)}</code></div><p><HighlightedText oldText={change.old_text} newText={change.new_text} side="old"/></p><div className="clause-ids">{change.old_clause_ids.join(', ') || 'No old clause'}</div></div>
        <div className="clause new-clause"><div className="clause-label">Updated wording <code>{report.new_version.version_id.slice(0, 7)}</code></div><p><HighlightedText oldText={change.old_text} newText={change.new_text} side="new"/></p><div className="clause-ids">{change.new_clause_ids.join(', ') || 'No new clause'}</div></div>
      </div>
      {change.context && <details className="context"><summary>Surrounding context</summary><p>{change.context}</p></details>}
      <p className="small muted evidence-topics">Previous topics: {change.old_categories.map(label).join(', ') || 'Uncategorized'}<br/>Updated topics: {change.new_categories.map(label).join(', ') || 'Uncategorized'}</p>
    </details>
    {analysis && <details className="audit"><summary>Model and evidence audit</summary>
      <p className="small muted">Model {analysis.model}, prompt {analysis.prompt_version}, {analysis.latency_ms.toFixed(0)} ms, status {analysis.status}.<br/>{new Date(analysis.timestamp).toLocaleString()}. Cost: {analysis.estimated_cost_usd === null ? 'not available' : `$${analysis.estimated_cost_usd.toFixed(6)}`}. Tokens: {analysis.usage.total_tokens ?? 'not reported'}.</p>
      {analysis.errors.map((e, i) => <p key={i} className="small error-text">{e}</p>)}
      {result?.evidence.map(e => <blockquote key={`${e.side}-${e.clause_id}`}><p className="small muted">{e.side === 'old' ? 'Previous' : 'Updated'} version {e.version_id.slice(0, 7)}, clause {e.clause_id}</p>{e.quote}</blockquote>)}
    </details>}
  </article>
}
