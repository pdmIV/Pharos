import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, ChevronRight, FileClock, Files, GitCompareArrows, LayoutDashboard, Moon, Plus, Search, Settings, ShieldCheck, Sun } from 'lucide-react'
import { api } from './api'
import type { Change, DocumentImportResult, Health, Policy, Report, Version } from './types'
import { date, ReportView } from './components/ReportView'
import { RedlineText } from './components/ChangeCard'
import { SettingsView } from './components/SettingsView'
import { AddDocumentsView } from './components/AddDocumentsView'
import { SavedDocument } from './components/SavedDocument'
import { label, topics } from './topics'
import { useAppearance } from './appearance'
import { AppearanceControls } from './components/AppearanceControls'
import { HeroSearch, Kbd } from './components/HeroSearch'

type View = 'dashboard' | 'replay' | 'details' | 'settings' | 'add'

const NAV = [
  { id: 'dashboard', text: 'Overview', Icon: LayoutDashboard },
  { id: 'replay', text: 'Compare', Icon: GitCompareArrows },
  { id: 'details', text: 'Report', Icon: Files },
  { id: 'add', text: 'Add documents', Icon: Plus },
  { id: 'settings', text: 'Settings', Icon: Settings },
] as const

const HEADINGS: Record<View, [string, string]> = {
  dashboard: ['See what changed in the fine print.', 'Understand how services change the rules for your information. Compare saved privacy policies and terms, with the original wording always in view.'],
  replay: ['Compare two versions.', 'Pick a policy and two archived versions. The exact text changes are found first, before any AI is involved.'],
  details: ['What do these changes mean for you?', 'Explore changes by topic, read a plain-language explanation, and check the original wording side by side.'],
  settings: ['AI settings', 'Connect a model to get plain-language explanations of changes. Text comparison works without it.'],
  add: ['Follow the services you use.', 'Add privacy policies and terms from other services. Use historical versions or start saving a history from a policy URL.'],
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
  const [refreshing, setRefreshing] = useState(false)
  const [sourceMessage, setSourceMessage] = useState('')
  const [versionRevision, setVersionRevision] = useState(0)
  const [recentCategory, setRecentCategory] = useState('all')
  const [recentSort, setRecentSort] = useState('recent')
  const appearance = useAppearance()
  const { dark, setDark } = appearance
  const requestId = useRef(0)
  const selected = policies.find(p => p.policy_id === policyId)
  const service = selected?.service_name || ''
  const services = [...new Set(policies.map(p => p.service_name))]

  const [searchSignal, setSearchSignal] = useState(0)
  const openSearch = () => { setView('dashboard'); setSearchSignal(n => n + 1) }
  useEffect(() => { window.scrollTo(0, 0) }, [view])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openSearch() } }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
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
    api.versions(policyId).then(v => { if (alive) { const pair = v.slice(-2); setVersions(v); setOldId(pair[0]?.version_id || ''); setNewId(pair[1]?.version_id || pair[0]?.version_id || '') } }).catch(e => { if (alive) setError(e.message) }).finally(() => { if (alive) setVersionsLoading(false) })
    return () => { alive = false }
  }, [policyId, versionRevision])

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
  function selectPolicy(id: string) { setPolicyId(id); setView('replay'); setError(''); setSourceMessage('') }
  function imported(result: DocumentImportResult) {
    setPolicies(prev => [...prev.filter(p => p.policy_id !== result.policy.policy_id), result.policy].sort((a, b) => a.service_name.localeCompare(b.service_name)))
    setVersionRevision(n => n + 1)
  }
  async function refreshSource() {
    if (!policyId) return
    setRefreshing(true); setError(''); setSourceMessage('')
    try { const result = await api.refreshDocument(policyId); imported(result); setSourceMessage(result.message) }
    catch (e) { setError((e as Error).message) }
    finally { setRefreshing(false) }
  }
  const reportTopics = (r: Report) => r.changes.flatMap(c => topics(c, r.analyses.find(a => a.change_id === c.change_id)))
  const recentCategories = [...new Set(recent.flatMap(reportTopics))].sort((a, b) => label(a).localeCompare(label(b)))
  const matchingCount = (r: Report) => r.changes.filter(c => recentCategory === 'all' || topics(c, r.analyses.find(a => a.change_id === c.change_id)).includes(recentCategory)).length
  const visibleRecent = recent.filter(r => recentCategory === 'all' || reportTopics(r).includes(recentCategory)).sort((a, b) => recentSort === 'matching' ? matchingCount(b) - matchingCount(a) : 0)
  const textualCount = recent.reduce((n, r) => n + r.changes.length, 0)
  const interpretedCount = recent.reduce((n, r) => n + r.analyses.filter(a => a.status === 'valid').length, 0)
  const validPair = !!oldId && !!newId && oldId !== newId && versions.findIndex(v => v.version_id === oldId) < versions.findIndex(v => v.version_id === newId)
  const excerpt = latestExcerpt(recent)
  const [title, intro] = HEADINGS[view]
  const heading = <div className="page-heading"><h1>{title}</h1><p>{intro}</p></div>

  return <div className="app-shell">
    <div className="glass-atmosphere" aria-hidden="true"><span/><span/><span/></div>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="masthead">
      <nav className="primary-nav" aria-label="Main navigation">
        {NAV.map(({ id, text, Icon }) => <button key={id} className="nav-item" aria-current={view === id ? 'page' : undefined} disabled={id === 'details' && !report} onClick={() => setView(id)}><Icon size={20} strokeWidth={1.75} aria-hidden="true"/><span>{text}</span></button>)}
      </nav>
      <a className="brand" href="#" aria-label="Pharos home" onClick={e => { e.preventDefault(); setView('dashboard') }}>
        <span className="brand-mark" aria-hidden="true"><img className="brand-logo" src="/pharos-mark.png" width="88" height="88" alt=""/></span>
      </a>
      <div className="masthead-foot">
        <p className="masthead-note">A CSCI 1953A research prototype. Runs on this computer.</p>
        <button className="icon-button" aria-label={dark ? 'Use light theme' : 'Use dark theme'} onClick={() => setDark(!dark)}>{dark ? <Sun size={20}/> : <Moon size={20}/>}</button>
      </div>
    </header>

    <div className="main-shell">
      <main id="main">
        <div className="workspace-toolbar"><span className="workspace-label"><span className="workspace-dot"/>Your privacy, in focus | Pharos AI</span><button className="toolbar-search" onClick={openSearch} aria-label="Search policies and reports"><Search size={16} aria-hidden="true"/><span>Search…</span><Kbd/></button><AppearanceControls appearance={appearance}/></div>
        {view === 'dashboard' ? <section className="hero">
          <div className="hero-copy">
            {!loading && <button className="hello-pill" onClick={() => setView('replay')}>Tracking {policies.length} {policies.length === 1 ? 'policy' : 'policies'} across {services.length} {services.length === 1 ? 'service' : 'services'}<span className="hello-chevron" aria-hidden="true"><ChevronRight size={14}/></span></button>}
            {heading}
            <HeroSearch policies={policies} recent={recent} focusSignal={searchSignal} onOpenPolicy={selectPolicy} onOpenReport={openReport} onAddDocuments={() => setView('add')} onSettings={() => setView('settings')}/>
            <div className="hero-actions"><button className="button primary" onClick={() => setView('replay')}>Start a comparison</button>{excerpt && <button className="button secondary" onClick={() => openReport(excerpt.report)}>Open latest report</button>}</div>
          </div>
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
              <div className="section-heading"><h2>Policies</h2><p className="muted">Your saved policies and terms. Choose one to compare its versions.</p><button className="text-button" onClick={() => setView('add')}>Add documents from another service</button></div>
              <div className="policy-grid">{policies.map(p => <button className="policy-card" key={p.policy_id} onClick={() => selectPolicy(p.policy_id)}>
                <span className="service-mark" aria-hidden="true">{p.service_name[0]}</span>
                <span className="policy-text"><strong>{p.service_name}</strong><span>{p.policy_type}</span><small>{p.collection_name || provenance(p)}</small></span>
                <ChevronRight className="policy-chevron" size={20} aria-hidden="true"/>
              </button>)}</div>
            </section>

            <section className="recent">
              <div className="section-heading"><h2>Recent comparisons</h2></div>
              {!!recent.length && <div className="filter-row"><select aria-label="Filter comparisons by category" value={recentCategory} onChange={e => setRecentCategory(e.target.value)}><option value="all">All categories</option>{recentCategories.map(c => <option key={c} value={c}>{label(c)}</option>)}</select><select aria-label="Sort comparisons" value={recentSort} onChange={e => setRecentSort(e.target.value)}><option value="recent">Most recent first</option><option value="matching">Most matching changes first</option></select></div>}
              {recent.length ? <div className="recent-list">{visibleRecent.slice(0, 8).map(r => {
                const severe = r.analyses.find(a => a.status === 'valid' && a.result?.severity === 'high')
                return <button className="recent-row" key={r.id} onClick={() => openReport(r)}>
                  <span className="grow"><strong>{r.policy.service_name} <span className="muted">{r.policy.policy_type}</span></strong><span>{date(r.old_version.timestamp)} to {date(r.new_version.timestamp)}</span></span>
                  <span className={`badge ${severe ? 'severity-high' : ''}`}>{recentCategory !== 'all' ? `${matchingCount(r)} matching changes` : severe ? 'Worth a close look' : `${r.changes.length} ${r.changes.length === 1 ? 'change' : 'changes'}`}</span>
                  <ChevronRight size={18} aria-hidden="true"/>
                </button>
              })}{!visibleRecent.length && <p className="empty">No comparisons match this category.</p>}</div> : <div className="empty compact"><FileClock size={24} aria-hidden="true"/><div><strong>Your first comparison starts here</strong><p>Compare two versions of a policy to see what changed.</p></div><button className="text-button" onClick={() => setView('replay')}>Compare versions</button></div>}
            </section>
          </>}

          {view === 'replay' && <section className="replay-layout">
            <div className="panel">
              {selected && <div className="source-refresh"><button className="button secondary" disabled={refreshing || comparing || analyzing || versionsLoading} onClick={refreshSource}>{refreshing ? 'Checking source...' : 'Check for newer versions'}</button>{sourceMessage && <p role="status">{sourceMessage}</p>}</div>}
              <div className="form-grid">
                <label>Service<select value={service} disabled={comparing || analyzing || refreshing} onChange={e => setPolicyId(policies.find(p => p.service_name === e.target.value)?.policy_id || '')}>{services.map(s => <option key={s}>{s}</option>)}</select></label>
                <label>Policy document<select value={policyId} disabled={comparing || analyzing || refreshing} onChange={e => setPolicyId(e.target.value)}>{policies.filter(p => p.service_name === service).map(p => <option value={p.policy_id} key={p.policy_id}>{p.policy_type}</option>)}</select></label>
                <label>Previous version<select value={oldId} disabled={versionsLoading || comparing || analyzing || refreshing} onChange={e => setOldId(e.target.value)}>{versions.map(v => <option key={v.version_id} value={v.version_id}>{date(v.timestamp)} ({v.version_id.slice(0, 7)})</option>)}</select></label>
                <label>Updated version<select value={newId} disabled={versionsLoading || comparing || analyzing || refreshing} onChange={e => setNewId(e.target.value)}>{versions.map(v => <option key={v.version_id} value={v.version_id}>{date(v.timestamp)} ({v.version_id.slice(0, 7)})</option>)}</select></label>
              </div>
              {versionsLoading && <p role="status" className="muted">Loading historical versions…</p>}
              {!versionsLoading && !validPair && <p className="notice">{versions.length === 1 ? 'One version is saved. Check for newer versions later to start comparing changes.' : 'Choose two different versions, with the updated version later in time.'}</p>}
              {!!newId && <SavedDocument key={`${policyId}-${newId}`} policyId={policyId} versionId={newId}/>}
              <div className="source-note"><ShieldCheck size={20} aria-hidden="true"/><div><strong>{provenance(selected)}</strong><p>Dates show when each version was saved, which can differ from when the policy took effect.</p>{selected?.repository && <a href={selected.repository} target="_blank" rel="noreferrer">View source repository <ArrowUpRight size={14} aria-hidden="true"/></a>}</div></div>
              <div className="form-footer"><span className="muted">Text comparison only. No AI is used.</span><button className="button primary" disabled={!validPair || comparing || versionsLoading || analyzing || refreshing} onClick={compare}>{comparing ? 'Comparing versions…' : 'Compare versions'}</button></div>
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

          {view === 'details' && report && <ReportView key={report.id} report={report} health={health} analyzing={analyzing} onAnalyze={analyze} onOpenSettings={() => setView('settings')}/>}
          {view === 'add' && <AddDocumentsView onImported={imported} onOpenPolicy={selectPolicy}/>}
          {view === 'settings' && <SettingsView onSaved={settings => setHealth({ status: 'ok', ai_enabled: settings.enabled, ai_configured: settings.ready, model: settings.model || null })}/>}
        </>}
        <footer className="page-footer"><p>An experiment in more understandable policies. This is not legal advice.</p><p>Pharos · Build {__PHAROS_BUILD__.source_hash.slice(0, 12)}</p></footer>
      </main>
    </div>
  </div>
}

function Stat({ title, number, detail }: { title: string; number: number; detail: string }) {
  return <div className="ledger-item"><dt>{title}</dt><dd>{number}</dd><p>{detail}</p></div>
}
