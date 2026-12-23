"""
One background question to the model. The answer is JSON.

Any OpenAI-compatible chat endpoint works (see settings.py). Only the background jobs come
through here: the live reply in a call does not. Every question's token count is saved in
the `spend` table, to work out what memory costs per person or per device.
"""
import json

import httpx

from . import store
from .settings import Settings


async def ask(db, s: Settings, step: str, prompt: str) -> dict:
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            s.base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": "Bearer " + s.api_key},
            json={"model": s.model, "response_format": {"type": "json_object"},
                  "messages": [{"role": "user", "content": prompt}], **s.extra})
    r.raise_for_status()
    data = r.json()
    usage = data.get("usage", {})
    store.add_spend(db, step, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
    return json.loads(data["choices"][0]["message"]["content"])
