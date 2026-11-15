import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.config import ROOT
from app.database import database
from app.documents.storage import save_document
from app.models import AnalysisResult, ChangeEvent, Policy, PolicyVersion, Service
from app.services.examples import load_examples, seed_examples
from app.providers.archive import SnapshotProvider


def test_new_workspace_matches_saved_public_desktop_examples(tmp_path):
    engine, sessions = database(f"sqlite:///{tmp_path / 'fresh.db'}")
    try:
        with sessions.begin() as db:
            assert seed_examples(db, ROOT / 'data/examples') is True
            for model, expected in [(Service, 5), (Policy, 7), (PolicyVersion, 19), (ChangeEvent, 7), (AnalysisResult, 48)]:
                assert db.scalar(select(func.count()).select_from(model)) == expected
            reports = list(db.scalars(select(ChangeEvent)))
            assert sum(len(r.report['changes']) for r in reports) == 100
            for result in db.scalars(select(AnalysisResult)):
                assert result.inputs == {'source': 'bundled_public_example'}
                assert result.attempts == []
        with sessions.begin() as db:
            assert seed_examples(db, ROOT / 'data/examples') is False
            assert db.scalar(select(func.count()).select_from(ChangeEvent)) == 7
    finally:
        engine.dispose()


def test_examples_do_not_replace_an_existing_workspace(tmp_path, document):
    engine, sessions = database(f"sqlite:///{tmp_path / 'existing.db'}")
    try:
        with sessions.begin() as db:
            original = document('My existing local policy.')
            save_document(db, original)
            # No attempt is made to read the example pack for an existing user.
            assert seed_examples(db, tmp_path / 'missing-examples') is False
            assert db.scalar(select(func.count()).select_from(Policy)) == 1
            assert db.scalar(select(PolicyVersion)).original_content == original.original_content
    finally:
        engine.dispose()


def test_changed_example_pack_is_rejected(tmp_path):
    for name in ['workspace.json', 'manifest.json']:
        (tmp_path / name).write_bytes((ROOT / 'data/examples' / name).read_bytes())
    with (tmp_path / 'workspace.json').open('ab') as stream:
        stream.write(b' ')
    with pytest.raises(ValueError, match='integrity'):
        load_examples(tmp_path)


def test_pristine_older_install_gets_the_populated_examples(tmp_path):
    engine, sessions = database(f"sqlite:///{tmp_path / 'older.db'}")
    try:
        with sessions.begin() as db:
            provider = SnapshotProvider()
            for policy in provider.list_policies():
                for version in provider.list_versions(policy.policy_id):
                    save_document(db, provider.get_version(policy.policy_id, version.version_id))
            assert db.scalar(select(func.count()).select_from(Policy)) == 3
            assert seed_examples(db, ROOT / 'data/examples') is True
            assert db.scalar(select(func.count()).select_from(Policy)) == 7
            assert db.scalar(select(func.count()).select_from(ChangeEvent)) == 7
    finally:
        engine.dispose()
