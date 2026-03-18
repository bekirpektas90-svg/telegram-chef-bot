import json
import base64
import anthropic
from bot.prompts import SYSTEM_PROMPT, VISION_PROMPT, RECIPE_PROMPT, INTENT_PROMPT
from bot.nutrition import format_nutrition_for_prompt


class ClaudeClient:
    def __init__(self, api_key: str):
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = "claude-sonnet-4-20250514"

    async def recognize_photo(self, image_bytes: bytes) -> list[str]:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": b64,
                            },
                        },
                        {"type": "text", "text": VISION_PROMPT},
                    ],
                }
            ],
        )
        text = response.content[0].text.strip()
        lines = text.split("\n")
        return [line.strip() for line in lines if line.strip()]

    async def suggest_recipes(
        self, ingredients: list[dict], profiles: list[dict] = None, preferences: list[dict] = None
    ) -> str:
        formatted = self.format_ingredients(ingredients)
        nutrition_info = format_nutrition_for_prompt(profiles) if profiles else ""
        preferences_text = self._format_preferences(preferences)
        prompt = RECIPE_PROMPT.format(
            ingredients=formatted,
            nutrition_info=nutrition_info,
            preferences_text=preferences_text,
        )
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    async def detect_intent(self, message: str, history: list[dict] = None) -> dict:
        history_text = ""
        if history:
            recent = history[-6:]
            lines = []
            for msg in recent:
                role = "Kullanıcı" if msg["role"] == "user" else "Şef Bot"
                lines.append(f"{role}: {msg['content']}")
            history_text = "\n".join(lines)
        prompt = INTENT_PROMPT.format(message=message, history=history_text or "Geçmiş yok.")
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return self.parse_intent_response(response.content[0].text.strip())

    async def chat(
        self, message: str, ingredients: list[dict], history: list[dict],
        profiles: list[dict] = None, preferences: list[dict] = None
    ) -> str:
        formatted_ingredients = self.format_ingredients(ingredients)
        nutrition_info = format_nutrition_for_prompt(profiles) if profiles else ""
        preferences_text = self._format_preferences(preferences)
        system = SYSTEM_PROMPT.format(
            ingredients=formatted_ingredients,
            nutrition_info=nutrition_info,
            preferences_text=preferences_text,
        )

        messages = []
        for msg in history:
            role = "user" if msg["role"] == "user" else "assistant"
            messages.append({"role": role, "content": msg["content"]})
        messages.append({"role": "user", "content": message})

        if not messages or messages[0]["role"] != "user":
            messages.insert(0, {"role": "user", "content": message})

        response = await self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=system,
            messages=messages,
        )
        return response.content[0].text.strip()

    def parse_intent_response(self, raw: str) -> dict:
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = "\n".join(cleaned.split("\n")[1:-1])
            data = json.loads(cleaned)
            return {
                "intent": data.get("intent", "chat"),
                "items": data.get("items", []),
                "response": data.get("response", ""),
            }
        except (json.JSONDecodeError, KeyError):
            return {"intent": "chat", "items": [], "response": raw}

    def _format_preferences(self, preferences: list[dict] = None) -> str:
        if not preferences:
            return ""
        lines = ["Kullanıcının tercihleri:"]
        for p in preferences:
            lines.append(f"- {p['preference']}")
        lines.append("\nBu tercihlere MUTLAKA uy.")
        return "\n".join(lines)

    def format_ingredients(self, items: list[dict]) -> str:
        if not items:
            return "Malzeme listesi boş."
        lines = []
        for item in items:
            if item.get("quantity"):
                lines.append(f"- {item['name']} ({item['quantity']})")
            else:
                lines.append(f"- {item['name']}")
        return "\n".join(lines)
