export interface Policy { policy_id: string; service_name: string; policy_type: string; source_url: string | null; repository: string | null; document_path: string | null; provenance: string; collection_id?: string | null; collection_name?: string | null }
export interface Version { policy_id: string; version_id: string; timestamp: string | null; commit_hash: string | null; source_url: string | null; raw_url: string | null }
export interface Change { change_id: string; change_type: 'added' | 'removed' | 'modified'; old_section_id: string | null; new_section_id: string | null; old_clause_ids: string[]; new_clause_ids: string[]; old_text: string | null; new_text: string | null; context: string | null; categories: string[]; old_categories: string[]; new_categories: string[] }
export interface Interpretation { categories: string[]; change_direction: string; severity: string; summary: string; user_impact: string; confidence: string; needs_human_review: boolean; evidence: { side: string; version_id: string; clause_id: string; quote: string }[] }
export interface Analysis { id: string; change_id: string; status: 'valid' | 'unavailable' | 'skipped'; model: string; prompt_version: string; timestamp: string; latency_ms: number; usage: Record<string, number>; estimated_cost_usd: number | null; result: Interpretation | null; errors: string[] }
export interface Report { id: string; status: string; created_at: string; policy: Policy; old_version: Version; new_version: Version; changes: Change[]; analyses: Analysis[]; errors: string[]; latency_ms: number }
export interface Health { status: string; ai_enabled: boolean; ai_configured: boolean; model: string | null }
export interface ModelSettings { enabled: boolean; endpoint: string; model: string; api_key_configured: boolean; ready: boolean }
export interface ModelSettingsUpdate { enabled: boolean; endpoint: string; model: string; api_key?: string; clear_api_key: boolean }
export interface ArchiveCollection { id: string; name: string; repository: string | null; supported: boolean }
export interface ArchiveDocument { path: string; service_name: string; policy_type: string; collection_id: string; collection_name: string }
export interface ArchiveCatalog { collections: ArchiveCollection[]; documents: ArchiveDocument[]; errors: { collection_id: string; collection_name: string; message: string }[] }
export interface DocumentImportRequest { source: 'archive' | 'web'; collection_id?: string; archive_path?: string; source_url?: string; service_name?: string; policy_type?: string; version_limit?: number }
export interface DocumentImportResult { policy: Policy; added_versions: number; total_versions: number; message: string }
export interface PolicyDocument extends Policy, Version { normalized_text: string; original_content: string }
