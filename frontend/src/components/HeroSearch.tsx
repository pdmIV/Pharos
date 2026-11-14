import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowRight, Search } from 'lucide-react'
import type { Policy, Report } from '../types'
import { label } from '../topics'
import { date } from './ReportView'

const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform)

export function Kbd() {
  return <span className="kbd-group" aria-hidden="true"><kbd>{isMac ? '⌘' : 'Ctrl'}</kbd><kbd>K</kbd></span>
}

type Result = { key: string; title: string; detail: string; run: () => void }

/**
 * Search across saved policies, saved comparisons (by service, document or
 * changed topic) and pages. Enter opens the top result; Escape clears.
 * `focusSignal` changes when Cmd/Ctrl+K is pressed anywhere in the app.
 */
export function HeroSearch({ policies, recent, focusSignal, onOpenPolicy, onOpenReport, onAddDocuments, onSettings }: {
  policies: Policy[]; recent: Report[]; focusSignal: number
  onOpenPolicy: (id: string) => void; onOpenReport: (r: Report) => void; onAddDocuments: () => void; onSettings: () => void
}) {
  const [query, setQuery] = useState('')
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => { if (focusSignal) input.current?.focus() }, [focusSignal])

  const results = useMemo<Result[]>(() => {
    const q = query.trim().toLowerCase()
    if (!q) return []
    const hit = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(' ').toLowerCase().includes(q)
    const seen = new Set<string>()
    const pages: Result[] = [
      { key: 'page-add', title: 'Add documents', detail: 'Follow another service', run: onAddDocuments },
      { key: 'page-settings', title: 'AI settings', detail: 'Connect a model for explanations', run: onSettings },
    ]
    return [
      ...policies.filter(p => hit(p.service_name, p.policy_type, p.collection_name)).map(p => ({ key: `p-${p.policy_id}`, title: `${p.service_name}, ${p.policy_type}`, detail: 'Compare versions', run: () => onOpenPolicy(p.policy_id) })),
      ...recent.filter(r => hit(r.policy.service_name, r.policy.policy_type, ...r.changes.flatMap(c => c.categories.flatMap(t => [t, label(t)]))))
        .filter(r => { const k = `${r.policy.policy_id}|${r.old_version.version_id}|${r.new_version.version_id}`; if (seen.has(k)) return false; seen.add(k); return true })
        .map(r => ({ key: `r-${r.id}`, title: `${r.policy.service_name}, ${r.policy.policy_type}`, detail: `Report: ${date(r.old_version.timestamp)} to ${date(r.new_version.timestamp)}, ${r.changes.length} changes`, run: () => onOpenReport(r) })),
      ...pages.filter(p => hit(p.title, p.detail)),
    ].slice(0, 8)
  }, [query, policies, recent, onOpenPolicy, onOpenReport, onAddDocuments, onSettings])

  const shortcuts: Result[] = [
    ...(policies[0] ? [{ key: 's-policy', title: `${policies[0].service_name} ${policies[0].policy_type}`, detail: '', run: () => onOpenPolicy(policies[0].policy_id) }] : []),
    ...(recent[0] ? [{ key: 's-report', title: 'Latest report', detail: '', run: () => onOpenReport(recent[0]) }] : []),
    { key: 's-add', title: 'Add a service', detail: '', run: onAddDocuments },
  ]

  return <div className="hero-search-block">
    <div className="hero-search" role="search">
      <label className="search-field">
        <Search size={20} aria-hidden="true"/>
        <input ref={input} type="search" aria-label="Search policies, reports and topics" placeholder="Search (e.g. retention, Claude.ai)" value={query}
          onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && results[0]) results[0].run(); if (e.key === 'Escape') setQuery('') }}/>
        <Kbd/>
      </label>
      {query.trim() && <div className="search-results">{results.length
        ? results.map(r => <button key={r.key} className="search-result" onClick={r.run}><span><strong>{r.title}</strong><small>{r.detail}</small></span><ArrowRight size={16} aria-hidden="true"/></button>)
        : <p className="search-empty">No policies, reports or topics match “{query.trim()}”.</p>}</div>}
    </div>
    <div className="shortcuts"><span>Search shortcuts:</span>{shortcuts.map(s => <button key={s.key} className="chip" onClick={s.run}>{s.title}</button>)}</div>
  </div>
}
