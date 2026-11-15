"""Seed a new workspace with evidence-checked public examples, without model calls."""
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.validator import validate_evidence
from app.documents.storage import save_document
from app.models import AnalysisResult, ChangeEvent, ChangeItem, Policy, PolicyVersion
from app.providers.archive import SnapshotProvider
from app.schemas import PolicyDocument, ReplayReport


class ExampleWorkspace(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal[1]
    documents: list[PolicyDocument]
    reports: list[ReplayReport]


def load_examples(directory: Path) -> ExampleWorkspace:
    raw = (directory / 'workspace.json').read_bytes()
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    if hashlib.sha256(raw).hexdigest() != manifest['sha256']:
        raise ValueError('Bundled example workspace failed its integrity check.')
    examples = ExampleWorkspace.model_validate_json(raw)
    documents = {(d.policy_id, d.version_id): d for d in examples.documents}
    if len(documents) != len(examples.documents):
        raise ValueError('Bundled examples contain duplicate document versions.')
    for report in examples.reports:
        old = documents[report.policy.policy_id, report.old_version.version_id]
        new = documents[report.policy.policy_id, report.new_version.version_id]
        changes = {c.change_id: c for c in report.changes}
        for analysis in report.analyses:
            if analysis.status != 'valid' or analysis.result is None:
                raise ValueError('Bundled examples must contain validated explanations only.')
            validate_evidence(analysis.result, changes[analysis.change_id], old, new)
    return examples


def seed_examples(db: Session, directory: Path) -> bool:
    # Also upgrade the untouched ten-snapshot workspace created by older installs.
    # Any imported policy, comparison, or changed source makes it an existing user
    # workspace, which we leave alone.
    ids = set(db.scalars(select(Policy.id)))
    if ids:
        original = SnapshotProvider()
        expected = {(p['policy_id'], v['version_id']): v['raw_sha256'] for p in original.manifest for v in p['versions']}
        actual = {(v.policy_id, v.version_id): v.document['raw_hash'] for v in db.scalars(select(PolicyVersion))}
        if ids != {p['policy_id'] for p in original.manifest} or actual != expected or db.scalar(select(ChangeEvent.id).limit(1)) is not None:
            return False
    examples = load_examples(directory)
    for document in examples.documents:
        save_document(db, document)
    for report in examples.reports:
        db.add(ChangeEvent(id=report.id, policy_id=report.policy.policy_id, created_at=report.created_at, report=report.model_dump(mode='json')))
        db.flush()
        for change in report.changes:
            db.add(ChangeItem(event_id=report.id, change_id=change.change_id, evidence=change.model_dump(mode='json')))
        for record in report.analyses:
            if db.get(AnalysisResult, record.id) is None:
                db.add(AnalysisResult(id=record.id, cache_key=f'bundled-example:{record.id}', policy_id=report.policy.policy_id, record=record.model_dump(mode='json'), inputs={'source': 'bundled_public_example'}, attempts=[]))
                db.flush()
    return True
