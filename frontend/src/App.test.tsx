import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { api } from './api'
import { HighlightedText } from './components/ChangeCard'
import { ReportView } from './components/ReportView'
import type { Report } from './types'

vi.mock('./api', () => ({ api: { policies: vi.fn(), health: vi.fn(), recent: vi.fn(), versions: vi.fn(), replay: vi.fn(), analyze: vi.fn(), modelSettings: vi.fn(), saveModelSettings: vi.fn(), archiveDocuments: vi.fn(), importDocument: vi.fn(), refreshDocument: vi.fn() } }))
const policy = { policy_id: 'example', service_name: 'Example', policy_type: 'Privacy Policy', source_url: null, repository: null, document_path: null, provenance: 'real_archive' }
const old = { policy_id: 'example', version_id: 'v1', timestamp: '2025-01-01T00:00:00Z', commit_hash: null, source_url: null, raw_url: null }
const updated = { ...old, version_id: 'v2', timestamp: '2025-02-01T00:00:00Z' }
const report: Report = { id: 'report1', status: 'completed', created_at: '2025-02-01T00:00:00Z', policy, old_version: old, new_version: updated, changes: [{ change_id: 'c1', change_type: 'modified', old_section_id: 'retention-1', new_section_id: 'retention-1', old_clause_ids: ['retention-1-p1'], new_clause_ids: ['retention-1-p1'], old_text: 'We retain data for 30 days.', new_text: 'We retain data for 365 days.', context: null, categories: ['data_retention'], old_categories: ['data_retention'], new_categories: ['data_retention'] }], analyses: [], errors: [], latency_ms: 8 }

beforeEach(() => {
  vi.resetAllMocks(); localStorage.clear()
  localStorage.setItem('theme', 'light')
  vi.mocked(api.policies).mockResolvedValue([policy])
  vi.mocked(api.health).mockResolvedValue({ status: 'ok', ai_enabled: false, ai_configured: false, model: null })
  vi.mocked(api.recent).mockResolvedValue([])
  vi.mocked(api.versions).mockResolvedValue([old, updated])
  vi.mocked(api.replay).mockResolvedValue(report)
  vi.mocked(api.modelSettings).mockResolvedValue({ enabled:false, endpoint:'', model:'', api_key_configured:false, ready:false })
})

describe('historical replay', () => {
  it('compares selected versions and exposes exact source wording without invented severity', async () => {
    render(<App/>)
    await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }))
    const compare = screen.getByRole('button', { name: 'Compare versions' })
    await waitFor(() => expect(compare).toBeEnabled())
    fireEvent.click(compare)
    await screen.findByText('1 textual change found')
    expect(api.replay).toHaveBeenCalledWith('example', 'v1', 'v2')
    expect(screen.getByText('Not yet explained')).toBeInTheDocument()
    expect(screen.getByText('30')).toHaveClass('removed')
    expect(screen.getByText('365')).toHaveClass('added')
    expect(screen.getByRole('button', { name: 'Explain changes' })).toBeDisabled()
    expect(api.analyze).not.toHaveBeenCalled()
  })

  it('prevents equal or reverse version comparisons', async () => {
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }))
    await waitFor(() => expect(screen.getByLabelText('Updated version')).toHaveValue('v2'))
    fireEvent.change(screen.getByLabelText('Updated version'), { target: { value: 'v1' } })
    expect(screen.getByRole('button', { name: 'Compare versions' })).toBeDisabled()
    expect(screen.getByText(/Choose two different versions/)).toBeInTheDocument()
  })

  it('surfaces retrieval failures and allows another attempt', async () => {
    vi.mocked(api.replay).mockRejectedValueOnce(new Error('Archive unavailable.'))
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }))
    const compare = screen.getByRole('button', { name: 'Compare versions' })
    await waitFor(() => expect(compare).toBeEnabled()); fireEvent.click(compare)
    expect(await screen.findByRole('alert')).toHaveTextContent('Archive unavailable.')
    expect(compare).toBeEnabled()
  })

  it('requests AI explicitly and shows validated model results', async () => {
    vi.mocked(api.health).mockResolvedValue({ status: 'ok', ai_enabled: true, ai_configured: true, model: 'test' })
    vi.mocked(api.analyze).mockResolvedValue({ ...report, analyses: [{ id: 'a1', change_id: 'c1', status: 'valid', model: 'test', prompt_version: 'v1', timestamp: '2025-02-01T00:00:00Z', latency_ms: 5, usage: {}, estimated_cost_usd: null, errors: [], result: { categories: ['data_retention'], change_direction: 'expanded', severity: 'medium', summary: 'The stated retention period is longer.', user_impact: 'Data may be retained longer.', confidence: 'medium', needs_human_review: true, evidence: [] } }] })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }))
    const compare = screen.getByRole('button', { name: 'Compare versions' }); await waitFor(() => expect(compare).toBeEnabled()); fireEvent.click(compare)
    await screen.findByText('1 textual change found')
    fireEvent.click(screen.getByRole('button', { name: 'Explain changes' }))
    expect(await screen.findByText('The stated retention period is longer.')).toBeInTheDocument()
    expect(api.analyze).toHaveBeenCalledWith('report1')
    expect(screen.getByText(/Take a closer look/)).toBeInTheDocument()
  })

  it('supports dark theme and persists the preference', async () => {
    render(<App/>); fireEvent.click(screen.getByRole('button', { name: 'Use dark theme' }))
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem('theme')).toBe('dark')
    await screen.findByText('Your first comparison starts here')
  })

  it('opens a new browser in the dark glass theme', async () => {
    localStorage.removeItem('theme')
    render(<App/>)
    await screen.findByText('Your first comparison starts here')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(screen.getByRole('button', { name:'Use light theme' })).toBeInTheDocument()
  })

  it('defaults to the sleek look and switches to liquid glass and back', async () => {
    const first = render(<App/>)
    await screen.findByText('Your first comparison starts here')
    expect(document.documentElement.dataset.look).toBe('sleek')
    fireEvent.click(screen.getByText('Appearance'))
    fireEvent.click(screen.getByRole('button', { name: 'Liquid glass' }))
    expect(document.documentElement.dataset.look).toBe('glass')
    expect(localStorage.getItem('look')).toBe('glass')
    first.unmount()
    render(<App/>)
    await screen.findByText('Your first comparison starts here')
    expect(document.documentElement.dataset.look).toBe('glass')
  })

  it('searches policies from the hero and opens the top match on Enter', async () => {
    render(<App/>); await screen.findByText('Your first comparison starts here')
    const search = screen.getByRole('searchbox', { name: 'Search policies, reports and topics' })
    fireEvent.change(search, { target: { value: 'privacy' } })
    expect(screen.getByRole('button', { name: /Example, Privacy Policy\s*Compare versions/ })).toBeInTheDocument()
    fireEvent.keyDown(search, { key: 'Enter' })
    expect(await screen.findByLabelText('Updated version')).toBeInTheDocument()
  })

  it('focuses the search from another page with Ctrl+K', async () => {
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }))
    fireEvent.keyDown(window, { key: 'k', ctrlKey: true })
    expect(await screen.findByRole('searchbox', { name: 'Search policies, reports and topics' })).toHaveFocus()
  })

  it('updates glass tint and opacity live and restores appearance after remounting', async () => {
    const first = render(<App/>)
    await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByText('Appearance'))
    fireEvent.change(screen.getByLabelText('Color tint'), { target:{ value:'270' } })
    fireEvent.change(screen.getByLabelText('Glass opacity'), { target:{ value:'85' } })
    fireEvent.click(screen.getByRole('button', { name:'Dark' }))
    expect(document.documentElement.style.getPropertyValue('--tint-hue')).toBe('270')
    expect(document.documentElement.style.getPropertyValue('--glass-opacity')).toBe('0.85')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem('glass-hue')).toBe('270')
    expect(localStorage.getItem('glass-opacity')).toBe('85')
    first.unmount()
    render(<App/>)
    await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByText('Appearance'))
    expect(screen.getByLabelText('Color tint')).toHaveValue('270')
    expect(screen.getByLabelText('Glass opacity')).toHaveValue('85')
    expect(screen.getByRole('button', { name:'Dark' })).toHaveAttribute('aria-pressed','true')
    fireEvent.click(screen.getByRole('button', { name:'Reset glass' }))
    expect(screen.getByLabelText('Color tint')).toHaveValue('215')
    expect(screen.getByLabelText('Glass opacity')).toHaveValue('62')
    expect(document.documentElement.dataset.theme).toBe('dark')
  })

  it('handles invalid saved appearance and lets Escape close the controls', async () => {
    localStorage.setItem('glass-hue', 'invalid')
    localStorage.setItem('glass-opacity', '999')
    render(<App/>)
    await screen.findByText('Your first comparison starts here')
    const trigger = screen.getByText('Appearance').closest('summary')!
    fireEvent.click(trigger)
    expect(screen.getByLabelText('Color tint')).toHaveValue('215')
    expect(screen.getByLabelText('Glass opacity')).toHaveValue('100')
    fireEvent.click(screen.getByRole('button', { name:'Use rose tint' }))
    expect(screen.getByLabelText('Color tint')).toHaveValue('335')
    fireEvent.keyDown(document, { key:'Escape' })
    expect(trigger.closest('details')).not.toHaveAttribute('open')
    expect(trigger).toHaveFocus()
  })

  it('acquires historical policies and makes them available for comparison immediately', async () => {
    const added = { ...policy, policy_id: 'other', service_name: 'Another Service' }
    vi.mocked(api.archiveDocuments).mockResolvedValue({ collections:[{ id:'genai-contrib', name:'Generative AI Contrib', repository:'https://github.com/OpenTermsArchive/genai-contrib-versions', supported:true }], documents:[{ path:'Another Service/Privacy Policy.md', service_name:'Another Service', policy_type:'Privacy Policy', collection_id:'genai-contrib', collection_name:'Generative AI Contrib' }], errors:[] })
    vi.mocked(api.importDocument).mockResolvedValue({ policy:added, added_versions:2, total_versions:2, message:'Saved 2 new versions.' })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    expect(api.archiveDocuments).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name:'Add documents' }))
    fireEvent.click(screen.getByRole('button', { name:'Load available documents' }))
    await screen.findByRole('option', { name:'Another Service - Privacy Policy (Generative AI Contrib)' })
    fireEvent.click(screen.getByRole('button', { name:'Save historical versions' }))
    await screen.findByText('Saved 2 new versions.')
    expect(api.importDocument).toHaveBeenCalledWith({ source:'archive', collection_id:'genai-contrib', archive_path:'Another Service/Privacy Policy.md', version_limit:2 })
    fireEvent.click(screen.getByRole('button', { name:'Compare saved versions' }))
    await waitFor(() => expect(screen.getByLabelText('Service')).toHaveValue('Another Service'))
    expect(api.versions).toHaveBeenCalledWith('other')
  })

  it('combines collection and text filters and imports the right copy of a document', async () => {
    vi.mocked(api.archiveDocuments).mockResolvedValue({
      collections:[
        { id:'genai-contrib', name:'Generative AI Contrib', repository:'https://github.com/OpenTermsArchive/genai-contrib-versions', supported:true },
        { id:'contrib', name:'Contrib', repository:'https://github.com/OpenTermsArchive/contrib-versions', supported:true },
      ],
      documents:[
        { path:'Example/Privacy Policy.md', service_name:'Example', policy_type:'Privacy Policy', collection_id:'genai-contrib', collection_name:'Generative AI Contrib' },
        { path:'Example/Privacy Policy.md', service_name:'Example', policy_type:'Privacy Policy', collection_id:'contrib', collection_name:'Contrib' },
        { path:'Other/Terms of Service.md', service_name:'Other', policy_type:'Terms of Service', collection_id:'contrib', collection_name:'Contrib' },
      ], errors:[],
    })
    vi.mocked(api.importDocument).mockResolvedValue({ policy, added_versions:2, total_versions:2, message:'Saved 2 new versions.' })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Add documents' }))
    fireEvent.click(screen.getByRole('button', { name:'Load available documents' }))
    await screen.findByLabelText('Collection')
    expect(within(screen.getByLabelText('Available documents')).getAllByRole('option')).toHaveLength(3)
    fireEvent.change(screen.getByLabelText('Collection'), { target:{ value:'contrib' } })
    expect(within(screen.getByLabelText('Available documents')).getAllByRole('option')).toHaveLength(2)
    fireEvent.change(screen.getByLabelText('Find a service or document'), { target:{ value:'Example' } })
    expect(within(screen.getByLabelText('Available documents')).getAllByRole('option')).toHaveLength(1)
    fireEvent.click(screen.getByRole('button', { name:'Save historical versions' }))
    await screen.findByText('Saved 2 new versions.')
    expect(api.importDocument).toHaveBeenCalledWith({ source:'archive', collection_id:'contrib', archive_path:'Example/Privacy Policy.md', version_limit:2 })
    fireEvent.change(screen.getByLabelText('Collection'), { target:{ value:'all' } })
    expect(within(screen.getByLabelText('Available documents')).getAllByRole('option')).toHaveLength(2)
    fireEvent.change(screen.getByLabelText('Find a service or document'), { target:{ value:'missing document' } })
    expect(screen.getByRole('button', { name:'Save historical versions' })).toBeDisabled()
    expect(screen.getByText(/No available documents match/)).toBeInTheDocument()
  })

  it('keeps collection failures visible while allowing successful collections to be used', async () => {
    vi.mocked(api.archiveDocuments).mockResolvedValue({
      collections:[
        { id:'genai-contrib', name:'Generative AI Contrib', repository:'https://github.com/OpenTermsArchive/genai-contrib-versions', supported:true },
        { id:'contrib', name:'Contrib', repository:'https://github.com/OpenTermsArchive/contrib-versions', supported:true },
      ],
      documents:[{ path:'Example/Privacy Policy.md', service_name:'Example', policy_type:'Privacy Policy', collection_id:'genai-contrib', collection_name:'Generative AI Contrib' }],
      errors:[{ collection_id:'contrib', collection_name:'Contrib', message:'Could not reach this archive.' }],
    })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Add documents' }))
    fireEvent.click(screen.getByRole('button', { name:'Load available documents' }))
    await screen.findByText('Contrib: Could not reach this archive.')
    expect(screen.getByRole('button', { name:'Save historical versions' })).toBeEnabled()
    fireEvent.change(screen.getByLabelText('Collection'), { target:{ value:'contrib' } })
    expect(screen.getByRole('button', { name:'Save historical versions' })).toBeDisabled()
    expect(screen.getByRole('option', { name:'Contrib' })).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Collection'), { target:{ value:'genai-contrib' } })
    expect(screen.queryByText('Contrib: Could not reach this archive.')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name:'Save historical versions' })).toBeEnabled()
  })

  it('saves a current policy URL and explains why a single version cannot be compared', async () => {
    const added = { ...policy, policy_id:'web-other', service_name:'Another Service', source_url:'https://example.test/privacy', provenance:'live_website' }
    vi.mocked(api.importDocument).mockResolvedValue({ policy:added, added_versions:1, total_versions:1, message:'Saved 1 new version.' })
    vi.mocked(api.versions).mockResolvedValue([old])
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Add documents' }))
    fireEvent.click(screen.getByRole('button', { name:'Add a policy URL' }))
    fireEvent.change(screen.getByLabelText('Service name'), { target:{ value:'Another Service' } })
    fireEvent.change(screen.getByLabelText('Policy URL'), { target:{ value:'https://example.test/privacy' } })
    fireEvent.click(screen.getByRole('button', { name:'Save policy' }))
    await screen.findByText('Saved 1 new version.')
    expect(api.importDocument).toHaveBeenCalledWith({ source:'web', source_url:'https://example.test/privacy', service_name:'Another Service', policy_type:'Privacy Policy' })
    fireEvent.click(screen.getByRole('button', { name:'View saved policy' }))
    expect(await screen.findByText(/One version is saved/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name:'Compare versions' })).toBeDisabled()
  })

  it('refreshes source versions and reports unchanged documents without claiming a new capture', async () => {
    vi.mocked(api.refreshDocument).mockResolvedValue({ policy, added_versions:0, total_versions:2, message:'No new versions found.' })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Compare' }))
    const check = await screen.findByRole('button', { name:'Check for newer versions' })
    await waitFor(() => expect(check).toBeEnabled())
    fireEvent.click(check)
    expect(await screen.findByText('No new versions found.')).toBeInTheDocument()
    expect(api.refreshDocument).toHaveBeenCalledWith('example')
  })

  it('ranks saved comparisons by the number of changes in a selected category', async () => {
    const share = { ...report.changes[0], categories:['third_party_data_sharing'] }
    vi.mocked(api.recent).mockResolvedValue([
      report,
      { ...report, id:'one', policy:{ ...policy, service_name:'One Match' }, changes:[share] },
      { ...report, id:'two', policy:{ ...policy, service_name:'Two Matches' }, changes:[share, { ...share, change_id:'second' }] },
    ])
    render(<App/>)
    const filter = await screen.findByLabelText('Filter comparisons by category')
    fireEvent.change(filter, { target:{ value:'third_party_data_sharing' } })
    fireEvent.change(screen.getByLabelText('Sort comparisons'), { target:{ value:'matching' } })
    const section = screen.getByRole('heading', { name:'Recent comparisons' }).closest('section')!
    const rows = within(section).getAllByRole('button')
    expect(rows).toHaveLength(2)
    expect(rows[0]).toHaveTextContent('Two Matches')
    expect(rows[0]).toHaveTextContent('2 matching changes')
  })

  it('saves model settings and refreshes AI availability without reloading', async () => {
    vi.mocked(api.saveModelSettings).mockResolvedValue({ enabled:true, endpoint:'https://api.openai.com/v1/chat/completions', model:'selected-model', api_key_configured:true, ready:true })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Settings' }))
    await screen.findByLabelText('Model ID')
    fireEvent.change(screen.getByLabelText('Model ID'), { target:{ value:'selected-model' } })
    fireEvent.change(screen.getByLabelText(/^API key/), { target:{ value:'test-key-only' } })
    fireEvent.click(screen.getByRole('switch', { name:'Enable AI explanations' }))
    fireEvent.click(screen.getByRole('button', { name:'Save settings' }))
    await screen.findByText('Settings saved. Changes apply immediately.')
    expect(api.saveModelSettings).toHaveBeenCalledWith({ enabled:true, endpoint:'https://api.openai.com/v1/chat/completions', model:'selected-model', api_key:'test-key-only', clear_api_key:false })
    expect(screen.getByLabelText(/^API key/)).toHaveValue('')
    expect(JSON.stringify(localStorage)).not.toContain('test-key-only')
    fireEvent.click(screen.getByRole('button', { name:'Overview' }))
    expect(await screen.findByText('Using selected-model')).toBeInTheDocument()
  })

  it('keeps a stored key when the password field is blank and offers explicit removal', async () => {
    vi.mocked(api.modelSettings).mockResolvedValue({ enabled:false, endpoint:'https://api.openai.com/v1/chat/completions', model:'existing-model', api_key_configured:true, ready:false })
    vi.mocked(api.saveModelSettings).mockResolvedValue({ enabled:false, endpoint:'https://api.openai.com/v1/chat/completions', model:'existing-model', api_key_configured:true, ready:false })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Settings' }))
    await screen.findByText('A key is already stored')
    expect(screen.getByLabelText(/^API key/)).toHaveValue('')
    fireEvent.click(screen.getByRole('button', { name:'Save settings' }))
    await screen.findByText('Settings saved. Changes apply immediately.')
    expect(vi.mocked(api.saveModelSettings).mock.calls[0][0]).not.toHaveProperty('api_key')
    fireEvent.click(screen.getByLabelText('Remove the stored key when saving'))
    expect(screen.getByLabelText(/^API key/)).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name:'Save settings' }))
    await waitFor(() => expect(api.saveModelSettings).toHaveBeenCalledTimes(2))
    expect(vi.mocked(api.saveModelSettings).mock.calls[1][0].clear_api_key).toBe(true)
  })

  it('preserves the form and surfaces a settings save error', async () => {
    vi.mocked(api.saveModelSettings).mockRejectedValue(new Error('Settings cannot be saved.'))
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Settings' }))
    await screen.findByLabelText('Model ID')
    fireEvent.change(screen.getByLabelText('Model ID'), { target:{ value:'selected-model' } })
    fireEvent.click(screen.getByRole('button', { name:'Save settings' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Settings cannot be saved.')
    expect(screen.getByLabelText('Model ID')).toHaveValue('selected-model')
    expect(screen.getByRole('button', { name:'Save settings' })).toBeEnabled()
  })
})

it('filters by both detected and AI categories and ranks estimated impact ahead of unexplained changes', () => {
  const sharing = { ...report.changes[0], change_id:'c2', categories:[], new_text:'We share your data with advertisers.' }
  const other = { ...report.changes[0], change_id:'c3', categories:[], old_text:'old miscellaneous text', new_text:'new miscellaneous text' }
  const analyzed: Report = { ...report, changes:[...report.changes, sharing, other], analyses:[{
    id:'a2', change_id:'c2', status:'valid', model:'test', prompt_version:'v2', timestamp:'2025-02-01T00:00:00Z', latency_ms:1, usage:{}, estimated_cost_usd:null, errors:[],
    result:{ categories:['third_party_data_sharing'], severity:'high', change_direction:'expanded', summary:'More companies may get your data.', user_impact:'Advertisers may now receive your information.', confidence:'medium', needs_human_review:false, evidence:[] },
  }] }
  render(<ReportView report={analyzed} health={null} analyzing={false} onAnalyze={vi.fn()} onOpenSettings={vi.fn()}/>)
  fireEvent.change(screen.getByLabelText('Sort changes'), { target:{ value:'impact' } })
  expect(within(screen.getAllByRole('article')[0]).getByRole('heading')).toHaveTextContent('More companies may get your data.')
  fireEvent.change(screen.getByLabelText('Filter by category'), { target:{ value:'third_party_data_sharing' } })
  expect(screen.getAllByRole('article')).toHaveLength(1)
  expect(screen.getByText('1 of 3')).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('Filter by category'), { target:{ value:'uncategorized' } })
  expect(screen.getAllByRole('article')).toHaveLength(1)
  fireEvent.change(screen.getByLabelText('Filter by category'), { target:{ value:'all' } })
  fireEvent.change(screen.getByLabelText('Sort changes'), { target:{ value:'category' } })
  expect(within(screen.getAllByRole('article')[0]).getByText('How long your data is kept')).toBeInTheDocument()
})

it('never shows inserted words on the previous side or deleted words on the updated side', () => {
  const { container, rerender } = render(<HighlightedText oldText="Keep thirty days" newText="Keep sixty days" side="old"/>)
  expect(container.textContent).toBe('Keep thirty days')
  expect(container.querySelector('mark')).toHaveClass('removed')
  rerender(<HighlightedText oldText="Keep thirty days" newText="Keep sixty days" side="new"/>)
  expect(container.textContent).toBe('Keep sixty days')
  expect(container.querySelector('mark')).toHaveClass('added')
})
