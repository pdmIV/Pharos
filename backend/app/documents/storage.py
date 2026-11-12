import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Policy, PolicyVersion, Service
from app.schemas import PolicyDocument


def save_document(db: Session, document: PolicyDocument) -> PolicyVersion:
    existing = db.scalar(select(PolicyVersion).where(PolicyVersion.policy_id == document.policy_id, PolicyVersion.version_id == document.version_id))
    if existing:
        if existing.document["raw_hash"] != document.raw_hash:
            raise ValueError("Immutable version conflict: source content changed for an existing identifier.")
        return existing
    service_id = re.sub(r"[^a-z0-9]+", "-", document.service_name.lower()).strip("-")
    if db.get(Service, service_id) is None:
        db.add(Service(id=service_id, name=document.service_name))
        db.flush()
    if db.get(Policy, document.policy_id) is None:
        from app.schemas import PolicyMetadata
        metadata = PolicyMetadata.model_validate(document.model_dump()).model_dump(mode="json")
        db.add(Policy(id=document.policy_id, service_id=service_id, metadata_json=metadata))
        db.flush()
    row = PolicyVersion(policy_id=document.policy_id, version_id=document.version_id, content_hash=document.content_hash, document=document.model_dump(mode="json"), original_content=document.original_content)
    db.add(row)
    db.flush()
    return row


def get_document(db: Session, policy_id: str, version_id: str) -> PolicyDocument:
    row = db.scalar(select(PolicyVersion).where(PolicyVersion.policy_id == policy_id, PolicyVersion.version_id == version_id))
    if row is None:
        raise LookupError("Policy version not found. Select an imported version belonging to this policy.")
    return PolicyDocument.model_validate(row.document)
