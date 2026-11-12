import json
from pathlib import Path
import pytest
from app.analysis.diff import clauses, compare

CASES = json.loads((Path(__file__).parent / "fixtures" / "synthetic_pairs.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_regression_pairs(case, document):
    old, new = document(case["old"]), document(case["new"], "v2")
    changes = compare(old, new)
    assert [(c.change_type, c.old_text, c.new_text) for c in changes] == [(e["type"], e["old"], e["new"]) for e in case["expected"]]
    predicted = {c.value for change in changes for c in change.categories}
    assert set(case["categories"]) <= predicted
    for c in changes:
        assert all(clauses(old)[p] in c.old_text for p in c.old_clause_ids)
        assert all(clauses(new)[p] in c.new_text for p in c.new_clause_ids)
    assert [c.change_id for c in compare(old, new)] == [c.change_id for c in changes]


def test_reordering_and_renumbered_paragraphs_preserve_evidence(document):
    old = document("# One\n\nFirst paragraph.\n\nSecond paragraph.\n\nThird paragraph.\n\n# Two\n\nAnother clause.")
    new = document("# Two\n\nAnother clause.\n\n# One\n\nFirst paragraph.\n\nInserted paragraph.\n\nSecond paragraph.\n\nThird paragraph.", "v2")
    changes = compare(old, new)
    assert len(changes) == 1
    assert changes[0].new_text == "Inserted paragraph."
    assert changes[0].new_clause_ids == ["one-1-p2"]
    assert "First paragraph." in changes[0].context
    assert "Second paragraph." in changes[0].context


def test_heading_only_change_and_duplicate_headings(document):
    old = document("# Privacy\n\nA long unchanged sentence about personal information.\n\n# Privacy\n\nAnother paragraph.")
    new = document("# Data Policy\n\nA long unchanged sentence about personal information.\n\n# Privacy\n\nAnother paragraph.", "v2")
    changes = compare(old, new)
    assert any(c.old_text == "Privacy" and c.new_text == "Data Policy" for c in changes)


def test_paragraph_wrapping_is_not_substantive(document):
    assert compare(document("# Privacy\n\nWe keep your\ndata safe."), document("# Privacy\n\nWe keep your data safe.", "v2")) == []


def test_wrong_policy_rejected(document):
    with pytest.raises(ValueError):
        compare(document("Hello"), document("World", "v2", "other-policy"))
