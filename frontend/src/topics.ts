import type { Analysis, Change } from './types'

export const TOPICS: Record<string, string> = {
  limitation_of_liability: 'Company responsibility',
  unilateral_modification: 'Changes to the rules',
  content_removal: 'Removing your content',
  jurisdiction: 'Where disputes are handled',
  choice_of_law: 'Which laws apply',
  mandatory_arbitration: 'How disputes are settled',
  unilateral_termination: 'Losing access to your account',
  acceptance_through_use: 'Agreeing by using the service',
  personal_data_collection: 'Information collected about you',
  third_party_data_sharing: 'Who gets your information',
  data_retention: 'How long your data is kept',
  advertising_and_tracking: 'Ads and tracking',
  user_consent: 'Your choices and permissions',
  data_deletion_rights: 'Deleting your data',
  data_portability: 'Getting a copy of your data',
  ai_training_or_automated_processing: 'AI training and automated decisions',
  other_privacy: 'Other privacy changes',
}

export function label(value: string) { return TOPICS[value] || value.replaceAll('_', ' ') }
export function topics(change: Change, analysis?: Analysis) {
  return [...new Set([...change.categories, ...(analysis?.status === 'valid' ? analysis.result?.categories || [] : [])])]
}
export const relevance: Record<string, string> = {
  high: 'Worth a close look', medium: 'May affect you', low: 'Small impact', informational: 'For your information',
}
export const direction: Record<string, string> = {
  expanded: 'The wording covers more than before', restricted: 'The wording covers less than before',
  clarified: 'The wording is clearer', administrative: 'An administrative update', ambiguous: 'The effect is unclear',
}
