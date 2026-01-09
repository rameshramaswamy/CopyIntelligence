import pytest
from unittest.mock import AsyncMock, patch
from src.llm.gateway import LLMGateway

@pytest.mark.asyncio
async def test_gateway_mock_response():
    # Arrange
    gateway = LLMGateway()
    mock_response = {
        "content": "This is a mocked AI response.",
        "usage": {"total_tokens": 10},
        "model_used": "gpt-4o-mock"
    }
    
    # Act
    # We patch litellm's async completion
    with patch("litellm.acompletion", new_callable=AsyncMock) as mock_create:
        mock_create.return_value.choices = [type('obj', (object,), {"message": type('obj', (object,), {"content": mock_response["content"]})})()]
        mock_create.return_value.usage = type('obj', (object,), {"_asdict": lambda: mock_response["usage"]})()
        mock_create.return_value.model = mock_response["model_used"]

        result = await gateway.generate("Test prompt")

    # Assert
    assert result["content"] == "This is a mocked AI response."
    assert result["usage"]["total_tokens"] == 10