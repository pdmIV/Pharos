import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { api } from './api'
import { HighlightedText } from './components/ChangeCard'
import type { Report } from './types'

vi.mock('./api', () => ({ api: { policies: vi.fn(), health: vi.fn(), recent: vi.fn(), versions: vi.fn(), replay: vi.fn(), analyze: vi.fn(), modelSettings: vi.fn(), saveModelSettings: vi.fn() } }))
const policy = { policy_id: 'example', service_name: 'Example', policy_type: 'Privacy Policy', source_url: null, repository: null, document_path: null, provenance: 'real_archive' }
const old = { policy_id: 'example', version_id: 'v1', timestamp: '2025-01-01T00:00:00Z', commit_hash: null, source_url: null, raw_url: null }
const updated = { ...old, version_id: 'v2', timestamp: '2025-02-01T00:00:00Z' }
const report: Report = { id: 'report1', status: 'completed', created_at: '2025-02-01T00:00:00Z', policy, old_version: old, new_version: updated, changes: [{ change_id: 'c1', change_type: 'modified', old_section_id: 'retention-1', new_section_id: 'retention-1', old_clause_ids: ['retention-1-p1'], new_clause_ids: ['retention-1-p1'], old_text: 'We retain data for 30 days.', new_text: 'We retain data for 365 days.', context: null, categories: ['data_retention'], old_categories: ['data_retention'], new_categories: ['data_retention'] }], analyses: [], errors: [], latency_ms: 8 }

beforeEach(() => {
  vi.resetAllMocks(); localStorage.clear()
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
    fireEvent.click(screen.getByRole('button', { name: 'Historical replay' }))
    const compare = screen.getByRole('button', { name: 'Compare versions' })
    await waitFor(() => expect(compare).toBeEnabled())
    fireEvent.click(compare)
    await screen.findByText('1 textual change found')
    expect(api.replay).toHaveBeenCalledWith('example', 'v1', 'v2')
    expect(screen.getByText('Unassessed')).toBeInTheDocument()
    expect(screen.getByText('30')).toHaveClass('removed')
    expect(screen.getByText('365')).toHaveClass('added')
    expect(screen.getByRole('button', { name: 'Generate AI interpretation' })).toBeDisabled()
    expect(api.analyze).not.toHaveBeenCalled()
  })

  it('prevents equal or reverse version comparisons', async () => {
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Historical replay' }))
    await waitFor(() => expect(screen.getByLabelText('Updated version')).toHaveValue('v2'))
    fireEvent.change(screen.getByLabelText('Updated version'), { target: { value: 'v1' } })
    expect(screen.getByRole('button', { name: 'Compare versions' })).toBeDisabled()
    expect(screen.getByText(/Choose two different versions/)).toBeInTheDocument()
  })

  it('surfaces retrieval failures and allows another attempt', async () => {
    vi.mocked(api.replay).mockRejectedValueOnce(new Error('Archive unavailable.'))
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Historical replay' }))
    const compare = screen.getByRole('button', { name: 'Compare versions' })
    await waitFor(() => expect(compare).toBeEnabled()); fireEvent.click(compare)
    expect(await screen.findByRole('alert')).toHaveTextContent('Archive unavailable.')
    expect(compare).toBeEnabled()
  })

  it('requests AI explicitly and shows validated model results', async () => {
    vi.mocked(api.health).mockResolvedValue({ status: 'ok', ai_enabled: true, ai_configured: true, model: 'test' })
    vi.mocked(api.analyze).mockResolvedValue({ ...report, analyses: [{ id: 'a1', change_id: 'c1', status: 'valid', model: 'test', prompt_version: 'v1', timestamp: '2025-02-01T00:00:00Z', latency_ms: 5, usage: {}, estimated_cost_usd: null, errors: [], result: { categories: ['data_retention'], change_direction: 'expanded', severity: 'medium', summary: 'The stated retention period is longer.', user_impact: 'Data may be retained longer.', confidence: 'medium', needs_human_review: true, evidence: [] } }] })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name: 'Historical replay' }))
    const compare = screen.getByRole('button', { name: 'Compare versions' }); await waitFor(() => expect(compare).toBeEnabled()); fireEvent.click(compare)
    await screen.findByText('1 textual change found')
    fireEvent.click(screen.getByRole('button', { name: 'Generate AI interpretation' }))
    expect(await screen.findByText('The stated retention period is longer.')).toBeInTheDocument()
    expect(api.analyze).toHaveBeenCalledWith('report1')
    expect(screen.getByText(/Human review requested/)).toBeInTheDocument()
  })

  it('supports dark theme and persists the preference', async () => {
    render(<App/>); fireEvent.click(screen.getByRole('button', { name: 'Use dark theme' }))
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem('theme')).toBe('dark')
    await screen.findByText('Your first comparison starts here')
  })

  it('saves model settings and refreshes AI availability without reloading', async () => {
    vi.mocked(api.saveModelSettings).mockResolvedValue({ enabled:true, endpoint:'https://api.openai.com/v1/chat/completions', model:'selected-model', api_key_configured:true, ready:true })
    render(<App/>); await screen.findByText('Your first comparison starts here')
    fireEvent.click(screen.getByRole('button', { name:'Settings' }))
    await screen.findByLabelText('Model ID')
    fireEvent.change(screen.getByLabelText('Model ID'), { target:{ value:'selected-model' } })
    fireEvent.change(screen.getByLabelText(/^API key/), { target:{ value:'test-key-only' } })
    fireEvent.click(screen.getByRole('switch', { name:'Enable AI interpretation' }))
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

it('never shows inserted words on the previous side or deleted words on the updated side', () => {
  const { container, rerender } = render(<HighlightedText oldText="Keep thirty days" newText="Keep sixty days" side="old"/>)
  expect(container.textContent).toBe('Keep thirty days')
  expect(container.querySelector('mark')).toHaveClass('removed')
  rerender(<HighlightedText oldText="Keep thirty days" newText="Keep sixty days" side="new"/>)
  expect(container.textContent).toBe('Keep sixty days')
  expect(container.querySelector('mark')).toHaveClass('added')
})
