from app.analysis.diff import clauses
from app.schemas import ChangeItem, Interpretation, PolicyDocument


def validate_evidence(result: Interpretation, change: ChangeItem, old: PolicyDocument, new: PolicyDocument) -> None:
    documents = {"old": old, "new": new}
    allowed = {"old": set(change.old_clause_ids), "new": set(change.new_clause_ids)}
    maps = {side: clauses(doc) for side, doc in documents.items()}
    seen = set()
    for e in result.evidence:
        if e.version_id != documents[e.side].version_id:
            raise ValueError("Evidence refers to the wrong document version.")
        if e.clause_id not in allowed[e.side] or maps[e.side].get(e.clause_id) != e.quote:
            raise ValueError("Evidence identifier or exact quotation does not match the submitted changed clauses.")
        key = (e.side, e.clause_id)
        if key in seen:
            raise ValueError("Duplicate evidence reference.")
        seen.add(key)
    required = {(side, clause) for side, ids in allowed.items() for clause in ids}
    if seen != required:
        raise ValueError("Evidence must cover every changed clause on both sides.")
