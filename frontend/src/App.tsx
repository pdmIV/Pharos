import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, ChevronRight, FileClock, Files, GitCompareArrows, LayoutDashboard, Moon, ScrollText, Settings, ShieldCheck, Sun } from 'lucide-react'
import { api } from './api'
import type { Change, Health, Policy, Report, Version } from './types'
import { date, ReportView } from './components/ReportView'
import { RedlineText } from './components/ChangeCard'
import { SettingsView } from './components/SettingsView'

type View = 'dashboard' | 'replay' | 'details' | 'settings'

const NAV = [
  { id: 'dashboard', text: 'Overview', Icon: LayoutDashboard },
  { id: 'replay', text: 'Compare', Icon: GitCompareArrows },
  { id: 'details', text: 'Report', Icon: Files },
  { id: 'settings', text: 'Settings', Icon: Settings },
] as const

const HEADINGS: Record<View, [string, string]> = {
  dashboard: ['See what changed in the fine print.', 'Compare archived versions of real privacy policies and terms, clause by clause, with the original wording always in view.'],
  replay: ['Compare two versions.', 'Pick a policy and two archived versions. The exact text changes are found first, before any AI is involved.'],
  details: ['What changed, word for word.', 'Each change shows the old and new wording side by side. AI explanations are optional and always cite the exact text.'],
  settings: ['AI settings', 'Connect a model to get plain-language explanations of changes. Text comparison works without it.'],
}

function provenance(p?: Policy) {
  return p?.provenance === 'real_archive' ? 'Real archived documents' : p?.provenance === 'live_website' ? 'Saved website snapshots' : 'Demonstration data'
}

/** Drop a leading Markdown list marker for display; the stored evidence is untouched. */
const stripBullet = (text: string | null) => text?.replace(/^\s*(?:[*+-]|\d+[.)])\s+/, '') ?? null

/** A recent modified clause that reads as prose: matched a topic, short enough to scan, few links or IDs. */
function latestExcerpt(recent: Report[]): { report: Report; change: Change } | null {
  const readable = (c: Change) => c.change_type === 'modified' && !!c.old_text && !!c.new_text
    && c.new_text.length >= 120 && c.new_text.length < 700 && !/https?:\/\/|\[[^\]]*\]\(/.test(c.new_text)
  for (const report of recent) {
    const change = report.changes.find(c => readable(c) && c.categories.length) || report.changes.find(readable)
    if (change) return { report, change }
  }
  return null
}

export default function App() {
  const [view, setView] = useState<View>('dashboard')
  const [policies, setPolicies] = useState<Policy[]>([])
  const [health, setHealth] = useState<Health | null>(null)
  const [recent, setRecent] = useState<Report[]>([])
  const [policyId, setPolicyId] = useState('')
  const [versions, setVersions] = useState<Version[]>([])
  const [oldId, setOldId] = useState('')
  const [newId, setNewId] = useState('')
  const [report, setReport] = useState<Report | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [versionsLoading, setVersionsLoading] = useState(false)
  const [comparing, setComparing] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [dark, setDark] = useState(() => { try { return localStorage.getItem('theme') === 'dark' } catch { return false } })
  const requestId = useRef(0)
  const selected = policies.find(p => p.policy_id === policyId)
  const service = selected?.service_name || ''
  const services = [...new Set(policies.map(p => p.service_name))]

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    try { localStorage.setItem('theme', dark ? 'dark' : 'light') } catch { /* storage unavailable */ }
  }, [dark])
  useEffect(() => { window.scrollTo(0, 0) }, [view])
  useEffect(() => {
    let alive = true
    Promise.all([api.policies(), api.health(), api.recent()]).then(([p, h, r]) => {
      if (!alive) return
      setPolicies(p); setHealth(h); setRecent(r); setPolicyId(p[0]?.policy_id || '')
    }).catch(e => { if (alive) setError(`Could not load the application: ${e.message}`) }).finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
  }, [])
  useEffect(() => {
    if (!policyId) return
    let alive = true
    setVersionsLoading(true); setVersions([]); setOldId(''); setNewId('')
    api.versions(policyId).then(v => { if (alive) { setVersions(v); setOldId(v[0]?.version_id || ''); setNewId(v[1]?.version_id || '') } }).catch(e => { if (alive) setError(e.message) }).finally(() => { if (alive) setVersionsLoading(false) })
    return () => { alive = false }
  }, [policyId])

  async function compare() {
    const id = ++requestId.current
    setComparing(true); setError(''); setReport(null)
    try { const r = await api.replay(policyId, oldId, newId); if (id === requestId.current) { setReport(r); setRecent(prev => [r, ...prev]); setView('details') } }
    catch (e) { setError((e as Error).message) }
    finally { setComparing(false) }
  }
  async function analyze() {
    if (!report) return
    setAnalyzing(true); setError('')
    try { const r = await api.analyze(report.id); setReport(r); setRecent(prev => prev.map(item => item.id === r.id ? r : item)) }
    catch (e) { setError((e as Error).message) }
    finally { setAnalyzing(false) }
  }
  function openReport(r: Report) { setReport(r); setView('details'); setError('') }
  function selectPolicy(id: string) { setPolicyId(id); setView('replay'); setError('') }
  const textualCount = recent.reduce((n, r) => n + r.changes.length, 0)
  const interpretedCount = recent.reduce((n, r) => n + r.analyses.filter(a => a.status === 'valid').length, 0)
  const validPair = !!oldId && !!newId && oldId !== newId && versions.findIndex(v => v.version_id === oldId) < versions.findIndex(v => v.version_id === newId)
  const excerpt = latestExcerpt(recent)
  const [title, intro] = HEADINGS[view]
  const heading = <div className="page-heading"><h1>{title}</h1><p>{intro}</p></div>

  return <div className="app-shell">
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="masthead">
      <a className="brand" href="#" onClick={e => { e.preventDefault(); setView('dashboard') }}>
        <span className="brand-mark" aria-hidden="true"><ScrollText size={20} strokeWidth={1.75}/></span>
        <span className="brand-name">Terms Observatory</span>
      </a>
      <nav className="primary-nav" aria-label="Main navigation">
        {NAV.map(({ id, text, Icon }) => <button key={id} className="nav-item" aria-current={view === id ? 'page' : undefined} disabled={id === 'details' && !report} onClick={() => setView(id)}><Icon size={20} strokeWidth={1.75} aria-hidden="true"/><span>{text}</span></button>)}
      </nav>
      <div className="masthead-foot">
        <p className="masthead-note">A CSCI 1953A research prototype. Runs on this computer.</p>
        <button className="icon-button" aria-label={dark ? 'Use light theme' : 'Use dark theme'} onClick={() => setDark(!dark)}>{dark ? <Sun size={20}/> : <Moon size={20}/>}</button>
      </div>
    </header>

    <div className="main-shell">
      <main id="main">
        {view === 'dashboard' ? <section className="hero">
          <div className="hero-copy">{heading}<div className="hero-actions"><button className="button primary" onClick={() => setView('replay')}>Start a comparison</button>{excerpt && <button className="button secondary" onClick={() => openReport(excerpt.report)}>Open latest report</button>}</div></div>
          {excerpt && <figure className="redline">
            <figcaption><strong>{excerpt.report.policy.service_name}, {excerpt.report.policy.policy_type}</strong><span>{date(excerpt.report.old_version.timestamp)} to {date(excerpt.report.new_version.timestamp)}</span></figcaption>
            <blockquote><RedlineText oldText={stripBullet(excerpt.change.old_text)} newText={stripBullet(excerpt.change.new_text)}/></blockquote>
            <p className="redline-legend"><del>Struck text</del> was removed. <ins>Underlined text</ins> was added.</p>
          </figure>}
        </section> : heading}

        {error && <div className="notice error" role="alert"><span>{error}</span><button className="text-button" onClick={() => window.location.reload()}>Reload application</button></div>}
        {loading ? <div className="empty" role="status">Loading your local archive…</div> : <>
          {view === 'dashboard' && <>
            <dl className="ledger">
              <Stat title="Archived policies" number={policies.length} detail={`${services.length} ${services.length === 1 ? 'service' : 'services'}`}/>
              <Stat title="Comparisons" number={recent.length} detail="Saved on this computer"/>
              <Stat title="Textual changes" number={textualCount} detail="Across saved comparisons"/>
              <Stat title="AI explanations" number={interpretedCount} detail={health?.ai_configured ? `Using ${health.model}` : 'AI interpretation is currently off'}/>
            </dl>

            <section className="collection">
              <div className="section-heading"><h2>Policies</h2><p className="muted">Complete documents from Open Terms Archive. Choose one to compare its versions.</p></div>
              <div className="policy-grid">{policies.map(p => <button className="policy-card" key={p.policy_id} onClick={() => selectPolicy(p.policy_id)}>
                <span className="service-mark" aria-hidden="true">{p.service_name[0]}</span>
                <span className="policy-text"><strong>{p.service_name}</strong><span>{p.policy_type}</span><small>{provenance(p)}</small></span>
                <ChevronRight className="policy-chevron" size={20} aria-hidden="true"/>
              </button>)}</div>
            </section>

            <section className="recent">
              <div className="section-heading"><h2>Recent comparisons</h2></div>
              {recent.length ? <div className="recent-list">{recent.slice(0, 8).map(r => {
                const severe = r.analyses.find(a => a.status === 'valid' && a.result?.severity === 'high')
                return <button className="recent-row" key={r.id} onClick={() => openReport(r)}>
                  <span className="grow"><strong>{r.policy.service_name} <span className="muted">{r.policy.policy_type}</span></strong><span>{date(r.old_version.timestamp)} to {date(r.new_version.timestamp)}</span></span>
                  <span className={`badge ${severe ? 'severity-high' : ''}`}>{severe ? 'High relevance' : `${r.changes.length} ${r.changes.length === 1 ? 'change' : 'changes'}`}</span>
                  <ChevronRight size={18} aria-hidden="true"/>
                </button>
              })}</div> : <div className="empty compact"><FileClock size={24} aria-hidden="true"/><div><strong>Your first comparison starts here</strong><p>Compare two versions of a policy to see what changed.</p></div><button className="text-button" onClick={() => setView('replay')}>Compare versions</button></div>}
            </section>
          </>}

          {view === 'replay' && <section className="replay-layout">
            <div className="panel">
              <div className="form-grid">
                <label>Service<select value={service} disabled={comparing || analyzing} onChange={e => setPolicyId(policies.find(p => p.service_name === e.target.value)?.policy_id || '')}>{services.map(s => <option key={s}>{s}</option>)}</select></label>
                <label>Policy document<select value={policyId} disabled={comparing || analyzing} onChange={e => setPolicyId(e.target.value)}>{policies.filter(p => p.service_name === service).map(p => <option value={p.policy_id} key={p.policy_id}>{p.policy_type}</option>)}</select></label>
                <label>Previous version<select value={oldId} disabled={versionsLoading || comparing || analyzing} onChange={e => setOldId(e.target.value)}>{versions.map(v => <option key={v.version_id} value={v.version_id}>{date(v.timestamp)} ({v.version_id.slice(0, 7)})</option>)}</select></label>
                <label>Updated version<select value={newId} disabled={versionsLoading || comparing || analyzing} onChange={e => setNewId(e.target.value)}>{versions.map(v => <option key={v.version_id} value={v.version_id}>{date(v.timestamp)} ({v.version_id.slice(0, 7)})</option>)}</select></label>
              </div>
              {versionsLoading && <p role="status" className="muted">Loading historical versions…</p>}
              {!versionsLoading && !validPair && <p className="notice">Choose two different versions, with the updated version later in time.</p>}
              <div className="source-note"><ShieldCheck size={20} aria-hidden="true"/><div><strong>{provenance(selected)}</strong><p>Dates show when the archive captured each version, which can differ from when the policy took effect.</p>{selected?.repository && <a href={selected.repository} target="_blank" rel="noreferrer">View source repository <ArrowUpRight size={14} aria-hidden="true"/></a>}</div></div>
              <div className="form-footer"><span className="muted">Text comparison only. No AI is used.</span><button className="button primary" disabled={!validPair || comparing || versionsLoading || analyzing} onClick={compare}>{comparing ? 'Comparing versions…' : 'Compare versions'}</button></div>
            </div>
            <aside className="replay-guide" aria-label="What happens next">
              <h2>What happens next</h2>
              <ol>
                <li><strong>The text is compared</strong><p>Changed sections and paragraphs are found with an exact, repeatable comparison.</p></li>
                <li><strong>You read the wording</strong><p>Old and new clauses appear side by side, with removed and added words marked.</p></li>
                <li><strong>AI can explain, if you want</strong><p>An optional explanation must quote the exact clauses, or it is rejected.</p></li>
              </ol>
            </aside>
          </section>}

          {view === 'details' && report && <ReportView report={report} health={health} analyzing={analyzing} onAnalyze={analyze} onOpenSettings={() => setView('settings')}/>}
          {view === 'settings' && <SettingsView onSaved={settings => setHealth({ status: 'ok', ai_enabled: settings.enabled, ai_configured: settings.ready, model: settings.model || null })}/>}
        </>}
        <footer className="page-footer"><p>An experiment in more understandable policies. This is not legal advice.</p><p>Local prototype. No scheduled monitoring.</p></footer>
      </main>
    </div>
  </div>
}

function Stat({ title, number, detail }: { title: string; number: number; detail: string }) {
  return <div className="ledger-item"><dt>{title}</dt><dd>{number}</dd><p>{detail}</p></div>
}
