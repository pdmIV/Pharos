from datetime import datetime
from enum import Enum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Category(str, Enum):
    liability = "limitation_of_liability"
    modification = "unilateral_modification"
    removal = "content_removal"
    jurisdiction = "jurisdiction"
    law = "choice_of_law"
    arbitration = "mandatory_arbitration"
    termination = "unilateral_termination"
    acceptance = "acceptance_through_use"
    collection = "personal_data_collection"
    sharing = "third_party_data_sharing"
    retention = "data_retention"
    advertising = "advertising_and_tracking"
    consent = "user_consent"
    deletion = "data_deletion_rights"
    portability = "data_portability"
    ai = "ai_training_or_automated_processing"
    other = "other_privacy"


class Paragraph(BaseModel):
    clause_id: str
    text: str
    position: int


class PolicySection(BaseModel):
    section_id: str
    heading: str | None
    text: str
    position: int
    paragraphs: list[Paragraph]


class PolicyMetadata(BaseModel):
    policy_id: str
    service_name: str
    policy_type: str
    source_url: str | None = None
    repository: str | None = None
    document_path: str | None = None
    provenance: str = "real_archive"
    collection_id: str | None = None
    collection_name: str | None = None


class PolicyVersionMetadata(BaseModel):
    policy_id: str
    version_id: str
    timestamp: datetime | None = None
    commit_hash: str | None = None
    source_url: str | None = None
    raw_url: str | None = None


class PolicyDocument(PolicyMetadata, PolicyVersionMetadata):
    retrieved_at: datetime | None = None
    content_hash: str
    raw_hash: str
    original_content: str
    normalized_text: str
    sections: list[PolicySection]


class ChangeItem(BaseModel):
    change_id: str
    change_type: Literal["added", "removed", "modified"]
    old_section_id: str | None = None
    new_section_id: str | None = None
    old_clause_ids: list[str] = []
    new_clause_ids: list[str] = []
    old_text: str | None = None
    new_text: str | None = None
    context: str | None = None
    old_categories: list[Category] = []
    new_categories: list[Category] = []
    categories: list[Category] = []


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    side: Literal["old", "new"]
    version_id: str
    clause_id: str
    quote: str = Field(min_length=1)


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    categories: list[Category]
    change_direction: Literal["expanded", "restricted", "clarified", "administrative", "ambiguous"]
    severity: Literal["informational", "low", "medium", "high"]
    summary: str = Field(min_length=1, max_length=2000)
    user_impact: str = Field(min_length=1, max_length=3000)
    evidence: list[Evidence] = Field(min_length=1)
    confidence: Literal["low", "medium", "high"]
    needs_human_review: bool


class ReplayRequest(BaseModel):
    policy_id: str
    old_version_id: str
    new_version_id: str
    analysis_mode: Literal["deterministic", "llm"] = "deterministic"

    @model_validator(mode="after")
    def distinct(self):
        if self.old_version_id == self.new_version_id:
            raise ValueError("Choose two different historical versions.")
        return self


class AnalysisRequest(BaseModel):
    replay_id: str


class DocumentImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source: Literal["archive", "web"]
    collection_id: str = Field(default="genai-contrib", min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]*$")
    archive_path: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=2000)
    service_name: str | None = Field(default=None, min_length=1, max_length=120)
    policy_type: str = Field(default="Privacy Policy", min_length=1, max_length=120)
    version_limit: int = Field(default=2, ge=1, le=10)

    @model_validator(mode="after")
    def required_source(self):
        if self.source == "archive" and not self.archive_path:
            raise ValueError("Choose a document from the archive.")
        if self.source == "web" and (not self.source_url or not self.service_name):
            raise ValueError("Enter a service name and policy URL.")
        return self


class DocumentImportResult(BaseModel):
    policy: PolicyMetadata
    added_versions: int
    total_versions: int
    message: str


class AnalysisRecord(BaseModel):
    id: str
    change_id: str
    status: Literal["valid", "unavailable", "skipped"]
    model: str
    prompt_version: str
    timestamp: datetime
    latency_ms: float
    usage: dict
    estimated_cost_usd: float | None
    result: Interpretation | None
    errors: list[str]
    failure_kind: Literal["provider", "validation", "budget"] | None = None


class ReplayReport(BaseModel):
    id: str
    status: Literal["completed", "partial"]
    created_at: datetime
    policy: PolicyMetadata
    old_version: PolicyVersionMetadata
    new_version: PolicyVersionMetadata
    changes: list[ChangeItem]
    analyses: list[AnalysisRecord]
    errors: list[str]
    latency_ms: float
