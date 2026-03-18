import json
import google.generativeai as genai
from bot.prompts import SYSTEM_PROMPT, VISION_PROMPT, RECIPE_PROMPT, INTENT_PROMPT


class GeminiClient:
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-2.0-flash-lite")

    async def recognize_photo(self, image_bytes: bytes) -> list[str]:
        response = await self.model.generate_content_async(
            [VISION_PROMPT, {"mime_type": "image/jpeg", "data": image_bytes}]
        )
        lines = response.text.strip().split("\n")
        return [line.strip() for line in lines if line.strip()]

    async def suggest_recipes(self, ingredients: list[dict]) -> str:
        formatted = self.format_ingredients(ingredients)
        prompt = RECIPE_PROMPT.format(ingredients=formatted)
        response = await self.model.generate_content_async(prompt)
        return response.text.strip()

    async def detect_intent(self, message: str) -> dict:
        prompt = INTENT_PROMPT.format(message=message)
        response = await self.model.generate_content_async(prompt)
        return self.parse_intent_response(response.text.strip())

    async def chat(self, message: str, ingredients: list[dict], history: list[dict]) -> str:
        formatted_ingredients = self.format_ingredients(ingredients)
        system = SYSTEM_PROMPT.format(ingredients=formatted_ingredients)

        contents = [system]
        for msg in history:
            contents.append(f"{msg['role']}: {msg['content']}")
        contents.append(f"user: {message}")

        response = await self.model.generate_content_async("\n\n".join(contents))
        return response.text.strip()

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
