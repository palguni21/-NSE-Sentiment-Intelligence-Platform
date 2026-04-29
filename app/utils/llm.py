"""
OpenRouter LLM wrapper.
Provides a simple async interface to the OpenRouter API (OpenAI-compatible).
"""
import logging
import asyncio
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class OpenRouterLLM:
    """Async wrapper for OpenRouter LLM API."""

    def __init__(
        self,
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 1500,
    ):
        self.model = model or settings.OPENROUTER_MODEL
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.base_url = settings.OPENROUTER_BASE_URL
        self.api_key = settings.OPENROUTER_API_KEY

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://nse-sentiment-platform.local",
            "X-Title": "NSE Sentiment Platform",
        }

    async def complete(
        self,
        prompt: str,
        system: Optional[str] = None,
        retries: int = 3,
    ) -> str:
        """
        Send a completion request to OpenRouter.
        Returns the text content of the first choice.
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

        for attempt in range(1, retries + 1):
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    response = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    )
                    response.raise_for_status()
                    data = response.json()
                    return data["choices"][0]["message"]["content"].strip()
            except httpx.HTTPStatusError as e:
                logger.warning(f"OpenRouter HTTP error (attempt {attempt}): {e.response.status_code} - {e.response.text}")
                if attempt == retries:
                    raise
                await asyncio.sleep(2 ** attempt)
            except Exception as e:
                logger.warning(f"OpenRouter error (attempt {attempt}): {e}")
                if attempt == retries:
                    raise
                await asyncio.sleep(2 ** attempt)

    async def complete_json(
        self,
        prompt: str,
        system: Optional[str] = None,
    ) -> dict:
        """
        Request JSON output from LLM.
        Adds JSON instruction to system prompt.
        """
        json_system = (system or "") + "\nYou MUST respond with valid JSON only. No markdown, no explanation."
        raw = await self.complete(prompt, system=json_system)
        import json
        # Strip possible markdown fences
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip().rstrip("```").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM JSON response: {e}\nRaw: {raw}")
            return {}


# Singleton instance
llm = OpenRouterLLM()
