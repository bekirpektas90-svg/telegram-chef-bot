import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from bot.gemini_client import GeminiClient


@pytest.fixture
def client():
    with patch("bot.gemini_client.genai") as mock_genai:
        mock_model = MagicMock()
        mock_genai.GenerativeModel.return_value = mock_model
        c = GeminiClient("fake-api-key")
        c.model = mock_model
        yield c


class TestParseIntent:
    def test_parse_add_intent(self, client):
        raw = '{"intent": "add", "items": ["elma", "armut"], "response": "Eklendi!"}'
        result = client.parse_intent_response(raw)
        assert result["intent"] == "add"
        assert result["items"] == ["elma", "armut"]

    def test_parse_chat_intent(self, client):
        raw = '{"intent": "chat", "items": [], "response": "Merhaba!"}'
        result = client.parse_intent_response(raw)
        assert result["intent"] == "chat"

    def test_parse_invalid_json_falls_back_to_chat(self, client):
        raw = "bu json değil"
        result = client.parse_intent_response(raw)
        assert result["intent"] == "chat"
        assert result["response"] == raw


class TestFormatIngredients:
    def test_format_with_items(self, client):
        items = [
            {"name": "domates", "quantity": None},
            {"name": "süt", "quantity": "1 litre"},
        ]
        result = client.format_ingredients(items)
        assert "domates" in result
        assert "süt (1 litre)" in result

    def test_format_empty(self, client):
        result = client.format_ingredients([])
        assert "boş" in result.lower() or "yok" in result.lower()
