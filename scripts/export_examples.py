"""Export public workspace examples without keys, configuration, or provider logs."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.schemas import PolicyDocument, ReplayReport
from app.services.examples import load_examples


def public_source(document: PolicyDocument) -> bool:
    repository = urlsplit(document.repository or '')
    if document.provenance == 'real_archive':
        return repository.scheme == 'https' and repository.netloc == 'github.com' and repository.path.startswith('/OpenTermsArchive/')
    # These are public legal pages fetched without authentication, not account data.
    source = urlsplit(document.source_url or '')
    return document.provenance == 'live_website' and source.scheme == 'https' and source.netloc == 'www.linkedin.com' and source.path.startswith('/legal/') and not source.query and not source.fragment


def main():
    database = ROOT / 'data' / 'tos-monitor.db'
    with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as db:
        documents = [PolicyDocument.model_validate_json(row[0]) for row in db.execute('SELECT document FROM policy_versions ORDER BY policy_id, version_id')]
        documents = [d for d in documents if public_source(d)]
        policies = {d.policy_id for d in documents}
        reports = []
        for row in db.execute('SELECT report FROM change_events ORDER BY created_at'):
            report = ReplayReport.model_validate_json(row[0])
            if report.policy.policy_id not in policies:
                continue
            report.analyses = [a for a in report.analyses if a.status == 'valid' and a.result is not None]
            # Provider diagnostics and request/response payloads are deliberately omitted.
            report.errors = ['One or more saved example explanations were unavailable.'] if report.status == 'partial' else []
            for record in report.analyses:
                record.errors = []
                record.usage = {}
                record.estimated_cost_usd = None
            reports.append(report)
    payload = {'schema_version': 1, 'documents': [d.model_dump(mode='json') for d in documents], 'reports': [r.model_dump(mode='json') for r in reports]}
    raw = (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    # Do not allow any locally configured credential to enter the export, even if
    # a provider happened to echo one into an otherwise valid explanation.
    settings_path = ROOT / 'data' / 'llm-settings.json'
    if settings_path.exists():
        key = json.loads(settings_path.read_text(encoding='utf-8')).get('llm_api_key')
        if key and (key.encode() in raw or json.dumps(key)[1:-1].encode() in raw):
            raise ValueError('Refusing to export examples containing a saved credential.')
    directory = ROOT / 'data' / 'examples'
    directory.mkdir(exist_ok=True)
    (directory / 'workspace.json').write_bytes(raw)
    manifest = {'schema_version': 1, 'sha256': hashlib.sha256(raw).hexdigest(), 'policies': len(policies), 'documents': len(documents), 'comparisons': len(reports), 'explanations': sum(len(r.analyses) for r in reports), 'notice': 'Public policy snapshots and saved comparisons. No credentials, provider payloads, or live API configuration.'}
    (directory / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    load_examples(directory)
    print(f'Exported {manifest["policies"]} public policies, {manifest["comparisons"]} comparisons, and {manifest["explanations"]} checked explanations.')


if __name__ == '__main__':
    main()
