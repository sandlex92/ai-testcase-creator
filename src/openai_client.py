# src/openai_client.py
import os
import requests
from typing import List, Dict, Optional

OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

def generate_completion(messages: List[Dict], model: str = "gpt-4o-mini",
                        max_tokens: int = 800, temperature: float = 0.2,
                        api_key: Optional[str] = None) -> str:
    """
    Generates a chat completion using OpenAI's Chat API.

    - messages: list of {"role": "system"/"user"/"assistant", "content": "..."}
    - api_key: if provided, used for this call only (not stored).
               if None, falls back to OPENAI_API_KEY env var.
    """
    key = api_key if api_key else os.getenv("OPENAI_API_KEY")
    if not key:
        raise EnvironmentError("OpenAI API key not provided. Pass api_key or set OPENAI_API_KEY env variable.")

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }

    resp = requests.post(OPENAI_API_URL, json=payload, headers=headers, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    # Adjust depending on response shape; returns assistant message content.
    return data["choices"][0]["message"]["content"]