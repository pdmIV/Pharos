import pytest
from app.documents.normalizer import normalize
from app.schemas import PolicyMetadata, PolicyVersionMetadata


@pytest.fixture
def document():
    def make(raw: str, version: str = "v1", policy: str = "test-policy"):
        return normalize(raw, PolicyMetadata(policy_id=policy, service_name="Synthetic Example", policy_type="Privacy Policy", provenance="synthetic"), PolicyVersionMetadata(policy_id=policy, version_id=version))
    return make
