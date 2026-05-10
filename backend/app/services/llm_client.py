from __future__ import annotations

import httpx

from app.config import settings


async def chat_completion(system_prompt: str, user_message: str, history: list[dict[str, str]]) -> str | None:
    if not settings.llm_api_key:
        return None

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for turn in history[-12:]:
        messages.append(turn)
    messages.append({"role": "user", "content": user_message})

    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1024,
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(url, json=body, headers=headers)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"].strip()
