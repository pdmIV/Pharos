import hashlib
from difflib import SequenceMatcher
from app.analysis.classifier import ClauseClassifier, RuleClassifier
from app.documents.normalizer import clean
from app.schemas import ChangeItem, Paragraph, PolicyDocument, PolicySection

DIFF_VERSION = "sections-sequence-v1"


def heading(section: PolicySection) -> list[Paragraph]:
    return [Paragraph(clause_id=f"{section.section_id}-heading", text=section.heading, position=-1)] if section.heading else []


def clauses(document: PolicyDocument) -> dict[str, str]:
    return {p.clause_id: p.text for s in document.sections for p in [*heading(s), *s.paragraphs]}


def align_sections(old: list[PolicySection], new: list[PolicySection]):
    pairs, unmatched = {}, set(range(len(new)))
    # Headings are anchors, so section reordering does not become mass deletion.
    anchors = [(SequenceMatcher(None, a.text, b.text, autojunk=False).ratio(), i, j)
               for i, a in enumerate(old) for j, b in enumerate(new)
               if clean(a.heading or "").casefold() == clean(b.heading or "").casefold()]
    for _, i, j in sorted(anchors, key=lambda row: (-row[0], row[1], row[2])):
        if i not in pairs and j in unmatched:
            pairs[i] = j
            unmatched.remove(j)
    candidates = []
    for i, a in enumerate(old):
        if i in pairs:
            continue
        for j in unmatched:
            b = new[j]
            score = SequenceMatcher(None, a.text, b.text, autojunk=False).ratio()
            if score >= .60:
                candidates.append((score, i, j))
    for _, i, j in sorted(candidates, reverse=True):
        if i not in pairs and j in unmatched:
            pairs[i] = j
            unmatched.remove(j)
    return pairs, unmatched


def compare(old: PolicyDocument, new: PolicyDocument, classifier: ClauseClassifier | None = None) -> list[ChangeItem]:
    if old.policy_id != new.policy_id:
        raise ValueError("Only versions of the same policy can be compared.")
    if old.content_hash == new.content_hash:
        return []
    classifier = classifier or RuleClassifier()
    changes = []

    def emit(a, b, old_section, new_section, context=None):
        old_text = "\n\n".join(p.text for p in a) or None
        new_text = "\n\n".join(p.text for p in b) or None
        if clean(old_text or "") == clean(new_text or ""):
            return
        old_cats = classifier.classify(old_text or "")
        new_cats = classifier.classify(new_text or "")
        seed = "|".join([old.policy_id, old.version_id, new.version_id, *[p.clause_id for p in a], *[p.clause_id for p in b]])
        changes.append(ChangeItem(change_id="change-" + hashlib.sha256(seed.encode()).hexdigest()[:20], change_type="modified" if a and b else "removed" if a else "added", old_section_id=old_section.section_id if old_section else None, new_section_id=new_section.section_id if new_section else None, old_clause_ids=[p.clause_id for p in a], new_clause_ids=[p.clause_id for p in b], old_text=old_text, new_text=new_text, context=context, old_categories=old_cats, new_categories=new_cats, categories=list(dict.fromkeys([*old_cats, *new_cats]))))

    pairs, unmatched = align_sections(old.sections, new.sections)
    for i, a in enumerate(old.sections):
        if i not in pairs:
            emit([*heading(a), *a.paragraphs], [], a, None)
            continue
        b = new.sections[pairs[i]]
        if a.heading != b.heading:
            emit(heading(a), heading(b), a, b)
        matcher = SequenceMatcher(None, [p.text for p in a.paragraphs], [p.text for p in b.paragraphs], autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            context = "\n".join([f"Old section: {a.heading or 'Preamble'}", *[p.text for p in a.paragraphs[max(0, i1-1):i1]], *[p.text for p in a.paragraphs[i2:i2+1]], f"New section: {b.heading or 'Preamble'}", *[p.text for p in b.paragraphs[max(0, j1-1):j1]], *[p.text for p in b.paragraphs[j2:j2+1]]])
            emit(a.paragraphs[i1:i2], b.paragraphs[j1:j2], a, b, context)
    for j in sorted(unmatched):
        b = new.sections[j]
        emit([], [*heading(b), *b.paragraphs], None, b)
    return changes
