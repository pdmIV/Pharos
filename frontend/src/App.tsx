import { useEffect, useRef, useState } from 'react'
import { Activity, ArrowRight, ArrowUpRight, BookOpen, Check, ChevronRight, CircleHelp, Clock3, FileClock, Files, FlaskConical, LayoutDashboard, Moon, Radio, Settings, ShieldCheck, Sun } from 'lucide-react'
import { api } from './api'
import type { Health, Policy, Report, Version } from './types'
import { date, ReportView } from './components/ReportView'
import { SettingsView } from './components/SettingsView'

type View = 'dashboard' | 'replay' | 'details' | 'settings'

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
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark')
  const requestId = useRef(0)
  const selected = policies.find(p => p.policy_id === policyId)
  const service = selected?.service_name || ''
  const services = [...new Set(policies.map(p => p.service_name))]

  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; localStorage.setItem('theme', dark ? 'dark' : 'light') }, [dark])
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

  return <div className="app-shell">
    <a className="skip-link" href="#main">Skip to content</a>
    <aside className="sidebar"><a className="brand" href="#" onClick={() => setView('dashboard')}><span className="brand-symbol"><Activity size={23}/></span><span>Terms<span className="brand-second">Observatory</span></span></a><div className="workspace-label">RESEARCH WORKSPACE <span>01</span></div>
    <nav aria-label="Main navigation">{([{ id: 'dashboard', text: 'Overview', Icon: LayoutDashboard }, { id: 'replay', text: 'Historical replay', Icon: FileClock }, { id: 'details', text: 'Change report', Icon: Files }, { id: 'settings', text: 'Settings', Icon: Settings }] as const).map(({ id, text, Icon }) => <button key={id} className={`nav-item ${view === id ? 'active' : ''}`} disabled={id === 'details' && !report} onClick={() => setView(id)}><Icon size={18}/>{text}{view === id && <span className="nav-dot"/>}</button>)}</nav>
    <div className="sidebar-note"><FlaskConical size={20}/><strong>Built for investigation</strong><p>Explore how policies change, with the original wording always in view.</p><span className="small">CSCI 1953A · Research prototype</span></div><div className="sidebar-bottom"><span className="status-dot"/>Local workspace <button aria-label={dark ? 'Use light theme' : 'Use dark theme'} onClick={() => setDark(!dark)}>{dark ? <Sun size={17}/> : <Moon size={17}/>}</button></div></aside>
    <div className="main-shell"><header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={14}/><strong>{view === 'dashboard' ? 'Overview' : view === 'replay' ? 'Historical replay' : view === 'settings' ? 'Settings' : 'Change report'}</strong></div><span className="research-badge"><FlaskConical size={14}/> Research prototype</span></header>
    <main id="main"><div className="page-heading"><div className="eyebrow">POLICY CHANGE INTELLIGENCE</div><h1>{view === 'dashboard' ? 'A clearer view of the fine print.' : view === 'replay' ? 'Revisit a policy. Reveal the changes.' : view === 'settings' ? 'Configure your AI model.' : 'Follow the evidence.'}</h1><p>{view === 'dashboard' ? 'Compare real policy versions and explore what changed, clause by clause.' : view === 'replay' ? 'Choose two archived versions. We’ll establish the textual changes first.' : view === 'settings' ? 'Manage your model connection and choose when to use AI interpretation.' : 'Exact wording, transparent classifications, and optional AI interpretation.'}</p></div>
    {error && <div className="notice error" role="alert">{error}<button className="text-button" onClick={() => window.location.reload()}>Reload application</button></div>}
    {loading ? <div className="empty" role="status">Loading your local archive…</div> : <>
    {view === 'dashboard' && <><div className="stats-grid"><Stat icon={<BookOpen size={19}/>} number={String(policies.length)} title="Archived policies" detail={`${services.length} services in this workspace`}/><Stat icon={<FileClock size={19}/>} number={String(recent.length)} title="Historical comparisons" detail="Saved locally for repeatable research"/><Stat icon={<Files size={19}/>} number={String(textualCount)} title="Textual changes" detail="Across saved comparisons"/><Stat icon={<ShieldCheck size={19}/>} number={String(interpretedCount)} title="Validated interpretations" detail={health?.ai_configured ? `Using ${health.model}` : 'AI interpretation is currently off'}/></div>
    <section className="replay-feature"><div className="feature-copy"><span className="feature-tag"><Clock3 size={14}/> HISTORICAL REPLAY</span><h2>Policies evolve.<br/>See exactly how.</h2><p>Explore real archived agreements, compare their wording, and keep every conclusion connected to its source.</p><button className="button primary" onClick={() => setView('replay')}>Start a comparison <ArrowRight size={17}/></button></div><div className="process-visual" aria-label="Archive to textual comparison to evidence"><div className="process-node"><div className="process-icon"><BookOpen size={21}/></div><div><strong>Real archived versions</strong><span>Immutable sources · Git commit history</span></div><Check size={17}/></div><div className="process-line"/><div className="process-node emphasized"><div className="process-icon"><Files size={21}/></div><div><strong>Deterministic comparison</strong><span>Added, removed, and modified clauses</span></div><Check size={17}/></div><div className="process-line"/><div className="process-node"><div className="process-icon"><ShieldCheck size={21}/></div><div><strong>Evidence you can inspect</strong><span>Exact wording before interpretation</span></div><Check size={17}/></div></div></section>
    <section className="collection"><div className="section-heading"><div><h2>Your policy collection <span className="count">{policies.length}</span></h2><p className="muted small">Complete documents from Open Terms Archive, ready for comparison.</p></div><span className="archive-label"><Radio size={14}/> Historical archive</span></div><div className="policy-grid">{policies.map((p, i) => <button className="policy-card" key={p.policy_id} onClick={() => selectPolicy(p.policy_id)}><div className="policy-card-top"><span className={`service-avatar avatar-${i % 3}`}>{p.service_name[0]}</span><ArrowUpRight size={18}/></div><h3>{p.service_name}</h3><p>{p.policy_type}</p><div className="policy-card-footer"><span className="status-dot"/>{p.provenance === 'real_archive' ? 'Real historical documents' : p.provenance === 'live_website' ? 'Manual website snapshots' : 'Synthetic demonstration'}</div></button>)}</div></section>
    <section className="recent"><div className="section-heading"><h2>Recent comparisons</h2><span className="muted small">This local workspace</span></div>{recent.length ? <div className="recent-list">{recent.slice(0, 8).map(r => { const severe = r.analyses.find(a => a.status === 'valid' && a.result?.severity === 'high'); return <button className="recent-row" key={r.id} onClick={() => openReport(r)}><div className="recent-icon"><FileClock size={18}/></div><div className="grow"><strong>{r.policy.service_name} <span className="muted">/ {r.policy.policy_type}</span></strong><span>{date(r.old_version.timestamp)} → {date(r.new_version.timestamp)}</span></div><span className={`badge ${severe ? 'severity-high' : ''}`}>{severe ? 'High relevance' : `${r.changes.length} textual changes`}</span><ChevronRight size={17}/></button> })}</div> : <div className="empty compact"><FileClock size={23}/><div><strong>Your first comparison starts here</strong><p>Run a historical replay to build your research history.</p></div><button className="text-button" onClick={() => setView('replay')}>Compare versions <ArrowRight size={15}/></button></div>}</section></>}
    {view === 'replay' && <section className="replay-layout"><div className="replay-panel"><div className="panel-heading"><span className="step-label">01</span><div><h2>Choose your source versions</h2><p className="muted small">All comparisons start with the original policy text.</p></div></div><div className="form-grid"><label>Service<select value={service} disabled={comparing || analyzing} onChange={e => setPolicyId(policies.find(p => p.service_name === e.target.value)?.policy_id || '')}>{services.map(s => <option key={s}>{s}</option>)}</select></label><label>Policy document<select value={policyId} disabled={comparing || analyzing} onChange={e => setPolicyId(e.target.value)}>{policies.filter(p => p.service_name === service).map(p => <option value={p.policy_id} key={p.policy_id}>{p.policy_type}</option>)}</select></label><label>Previous version<select value={oldId} disabled={versionsLoading || comparing || analyzing} onChange={e => setOldId(e.target.value)}>{versions.map(v => <option key={v.version_id} value={v.version_id}>{date(v.timestamp)} · {v.version_id.slice(0, 7)}</option>)}</select></label><label>Updated version<select value={newId} disabled={versionsLoading || comparing || analyzing} onChange={e => setNewId(e.target.value)}>{versions.map(v => <option key={v.version_id} value={v.version_id}>{date(v.timestamp)} · {v.version_id.slice(0, 7)}</option>)}</select></label></div>
    {versionsLoading && <p role="status" className="muted">Loading historical versions…</p>}{!versionsLoading && !validPair && <p className="notice">Choose two different versions, with the updated version later in time.</p>}<div className="source-note"><ShieldCheck size={18}/><div><strong>{selected?.provenance === 'real_archive' ? 'Real archived policy documents' : selected?.provenance === 'live_website' ? 'Manually retrieved website snapshots' : 'Synthetic demonstration'}</strong><p>Archive timestamps indicate capture time. They may differ from a policy’s effective date.</p>{selected?.repository && <a href={selected.repository} target="_blank" rel="noreferrer">View source repository <ArrowUpRight size={13}/></a>}</div></div><div className="form-footer"><span className="small muted">Deterministic comparison · No AI call</span><button className="button primary" disabled={!validPair || comparing || versionsLoading || analyzing} onClick={compare}>{comparing ? 'Comparing versions…' : 'Compare versions'}<ArrowRight size={17}/></button></div></div><aside className="replay-guide"><span className="eyebrow">WHAT HAPPENS NEXT</span><h3>Evidence comes first.</h3><ol><li><strong>Compare the text</strong><p>Find changed sections and paragraphs using deterministic algorithms.</p></li><li><strong>Inspect the wording</strong><p>Review old and new clauses with visible highlights and source references.</p></li><li><strong>Explore the implications</strong><p>Optionally request an AI explanation. Invalid evidence references are rejected.</p></li></ol><p className="small muted"><CircleHelp size={15}/> This prototype supports research. AI estimates are subject to human review.</p></aside></section>}
    {view === 'details' && report && <ReportView report={report} health={health} analyzing={analyzing} onAnalyze={analyze} onOpenSettings={() => setView('settings')}/>}
    {view === 'settings' && <SettingsView onSaved={settings => setHealth({ status: 'ok', ai_enabled: settings.enabled, ai_configured: settings.ready, model: settings.model || null })}/>}
    </>}<footer className="page-footer"><span><FlaskConical size={14}/> An experiment in more understandable policies.</span><span>Local prototype · No scheduled monitoring</span></footer></main></div>
  </div>
}

function Stat({ icon, number, title, detail }: { icon: React.ReactNode; number: string; title: string; detail: string }) { return <div className="stat-card"><div className="stat-top"><span>{title}</span>{icon}</div><strong>{number}</strong><p>{detail}</p></div> }
