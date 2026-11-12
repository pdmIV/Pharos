import { diffWords } from 'diff'
import type { Analysis, Change, Report } from '../types'
import { ChevronDown, FileText, Sparkles } from 'lucide-react'

export function label(value: string) { return value.replaceAll('_', ' ') }
export function HighlightedText({ oldText, newText, side }: { oldText: string | null; newText: string | null; side: 'old' | 'new' }) {
  if (!(side === 'old' ? oldText : newText)) return <span className="muted">No clause in this version.</span>
  return <>{diffWords(oldText || '', newText || '').filter(part => side === 'old' ? !part.added : !part.removed).map((part, i) => part.added || part.removed ? <mark key={i} className={side === 'old' ? 'removed' : 'added'}>{part.value}</mark> : <span key={i}>{part.value}</span>)}</>
}

export function ChangeCard({ change, analysis, report, index }: { change: Change; analysis?: Analysis; report: Report; index: number }) {
  const result = analysis?.status === 'valid' ? analysis.result : null
  const section = label((change.new_section_id || change.old_section_id || 'Clause').replace(/-\d+$/, '').replaceAll('-', ' '))
  return <article className="change-card">
    <div className="change-heading"><span className="change-number">{String(index + 1).padStart(2, '0')}</span><div className="grow"><div className="eyebrow">{change.change_type} clause</div><h3>{result?.summary || section}</h3></div><span className={`badge severity-${result?.severity || 'none'}`}>{result ? `${result.severity} relevance` : 'Unassessed'}</span></div>
    <div className="tags">{change.categories.length ? change.categories.map(c => <span className="tag" key={c}>{label(c)}</span>) : <span className="muted small">No rule-based topic label</span>}<span className="muted small">Lexical classification</span></div>
    {result ? <div className="interpretation"><div className="eyebrow"><Sparkles size={14}/> AI interpretation · {result.confidence} confidence</div><p>{result.user_impact}</p><div className="small muted">Direction: {result.change_direction} · AI topics: {result.categories.map(label).join(', ') || 'Uncategorized'}{result.needs_human_review && ' · Human review requested'}</div></div> : <div className="interpretation neutral"><FileText size={16}/><span>{analysis ? 'Interpretation unavailable. The textual evidence is preserved below.' : 'Textual change detected. Generate an AI interpretation to explore potential implications.'}</span></div>}
    <details className="evidence" open={index === 0}><summary><span>Inspect exact wording</span><ChevronDown size={16}/></summary><div className="clause-grid"><div className="clause old-clause"><div className="clause-label">Previous wording <span>{report.old_version.version_id.slice(0, 7)}</span></div><p><HighlightedText oldText={change.old_text} newText={change.new_text} side="old"/></p><div className="clause-ids">{change.old_clause_ids.join(' · ') || 'No old clause'}</div></div><div className="clause new-clause"><div className="clause-label">Updated wording <span>{report.new_version.version_id.slice(0, 7)}</span></div><p><HighlightedText oldText={change.old_text} newText={change.new_text} side="new"/></p><div className="clause-ids">{change.new_clause_ids.join(' · ') || 'No new clause'}</div></div></div>
    {change.context && <details className="context"><summary>Surrounding context</summary><p>{change.context}</p></details>}
    <div className="small muted evidence-topics">Previous topics: {change.old_categories.map(label).join(', ') || 'Uncategorized'}<br/>Updated topics: {change.new_categories.map(label).join(', ') || 'Uncategorized'}</div>
    </details>
    {analysis && <details className="audit"><summary>Model & evidence audit</summary><p className="small muted">{analysis.model} · {analysis.prompt_version} · {analysis.latency_ms.toFixed(0)} ms · {analysis.status}<br/>{new Date(analysis.timestamp).toLocaleString()} · Cost: {analysis.estimated_cost_usd === null ? 'not available' : `$${analysis.estimated_cost_usd.toFixed(6)}`} · Tokens: {analysis.usage.total_tokens ?? 'not reported'}</p>{analysis.errors.map((e, i) => <p key={i} className="small error-text">{e}</p>)}{result?.evidence.map(e => <blockquote key={`${e.side}-${e.clause_id}`}><div className="eyebrow">{e.side} · {e.version_id.slice(0, 7)} · {e.clause_id}</div>{e.quote}</blockquote>)}</details>}
  </article>
}
