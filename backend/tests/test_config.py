import pytest
from pydantic import ValidationError
from app.config import Settings


def test_example_env_loads_with_empty_optional_prices(tmp_path):
    path = tmp_path / '.env'
    path.write_text('AI_ENABLED=false\nLLM_ENDPOINT=\nLLM_MODEL=\nLLM_INPUT_PRICE_PER_MILLION=\nLLM_OUTPUT_PRICE_PER_MILLION=\nTRUSTED_POLICY_URLS=[]\n')
    settings = Settings(_env_file=path)
    assert settings.llm_input_price_per_million is None
    assert settings.llm_output_price_per_million is None


@pytest.mark.parametrize('endpoint', ['https://secret@example.test/api', 'https://example.test/api?key=secret', 'file:///local'])
def test_endpoint_cannot_persist_embedded_secrets(endpoint):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, llm_endpoint=endpoint)
