"""Chat handler: OpenAI-compatible endpoint when configured, otherwise Ollama.

Bisa dipakai untuk OpenAI asli, atau endpoint OpenAI-compatible lain
(misalnya OpenRouter dengan model Claude). MODUL ini sengaja tetap bernama
``text_qwen`` agar endpoint lama tidak perlu diubah.
"""

import json
import re
from typing import Any

import httpx

from config import settings


def use_openai() -> bool:
    return bool(settings.openai_base_url and settings.openai_api_key)


def provider() -> str:
    return "openai-compatible" if use_openai() else "ollama"


def active_model() -> str:
    return settings.openai_model if use_openai() else settings.ollama_model


def extractor_model() -> str:
    return settings.openai_extractor_model if use_openai() else settings.extractor_model


def _connection() -> tuple[str, str]:
    """Return (base_url, api_key) for the active provider."""
    if use_openai():
        return str(settings.openai_base_url), str(settings.openai_api_key)
    return settings.ollama_base_url, settings.ollama_api_key


def _endpoint() -> str:
    base_url, _ = _connection()
    return f"{base_url.rstrip('/')}/chat/completions"


def _headers() -> dict[str, str]:
    base_url, api_key = _connection()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    # Azure OpenAI v1 menerima Bearer atau header `api-key`. Kirim keduanya
    # supaya tidak perlu mengubah konfigurasi saat endpoint Azure dipakai.
    if "openai.azure.com" in base_url:
        headers["api-key"] = api_key
    return headers


def is_available(timeout: float = 2.0) -> bool:
    """Cheap readiness probe used by /health and the extractor fallback."""
    if use_openai():
        # Endpoint berbayar kadang tidak menyediakan /models; anggap siap
        # selama BASE_URL + API key terkonfigurasi.
        return True

    url = f"{settings.ollama_base_url.rstrip('/')}/models"
    try:
        response = httpx.get(url, headers=_headers(), timeout=timeout)
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def chat_completion(
    messages: list[dict[str, str]],
    *,
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> str:
    payload = {
        "model": model or active_model(),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    try:
        response = httpx.post(
            _endpoint(),
            headers=_headers(),
            json=payload,
            timeout=settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        return str(data["choices"][0]["message"]["content"]).strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise RuntimeError(f"{provider()} request failed: {exc}") from exc


def generate_json(prompt: str, *, model: str | None = None) -> dict[str, Any]:
    """Ask the model for a single JSON object; strip optional markdown fences."""
    raw = chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "Kamu adalah ekstraktor konteks. Balas HANYA dengan satu objek JSON "
                    "yang valid, tanpa penjelasan dan tanpa markdown."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        model=model or extractor_model(),
        temperature=0.0,
        max_tokens=512,
    )
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Model did not return a JSON object")
    return parsed
