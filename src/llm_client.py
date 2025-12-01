import os
import time
import random
import requests
from typing import List, Dict, Optional, Tuple

# Endpoints
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"  # Groq exposes OpenAI-compatible API
# For HuggingFace we'll use the Inference API model URL; you will provide full model path
# e.g. https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2
# or you can provide token and model name and we will build URL.

_RETRY_STATUS = {429, 502, 503, 504}

def _sleep_with_jitter(base_seconds: float, attempt: int):
    exp = base_seconds * (2 ** (attempt - 1))
    jitter = random.uniform(0, base_seconds)
    to_sleep = min(exp + jitter, 60)
    time.sleep(to_sleep)

# ---- OpenAI / Groq (OpenAI-compatible) request with retry/backoff ----
def _post_with_retries(url: str, headers: Dict, payload: Dict,
                       max_retries: int = 6, base_backoff: float = 1.0, timeout: int = 60) -> Dict:
    attempt = 0
    last_exc = None
    while attempt < max_retries:
        attempt += 1
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in _RETRY_STATUS:
                retry_after = resp.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = float(retry_after)
                        time.sleep(min(wait, 60.0))
                    except Exception:
                        _sleep_with_jitter(base_backoff, attempt)
                else:
                    _sleep_with_jitter(base_backoff, attempt)
                last_exc = requests.HTTPError(f"{resp.status_code} {resp.reason}: {resp.text}")
                continue
            # non-retriable
            resp.raise_for_status()
        except requests.exceptions.RequestException as exc:
            last_exc = exc
            if attempt < max_retries:
                _sleep_with_jitter(base_backoff, attempt)
                continue
            break

    raise RuntimeError(f"Request to {url} failed after {max_retries} attempts. Last error: {last_exc}")

# ---- OpenAI provider ----
def try_openai(messages: List[Dict], model: str, api_key: str, max_tokens: int = 800, temperature: float = 0.2) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    data = _post_with_retries(OPENAI_URL, headers, payload)
    # pick assistant message text
    return data["choices"][0]["message"]["content"]

# ---- Groq provider (OpenAI-compatible) ----
def try_groq(messages: List[Dict], model: str, api_key: str, max_tokens: int = 800, temperature: float = 0.2) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    data = _post_with_retries(GROQ_URL, headers, payload)
    return data["choices"][0]["message"]["content"]

# ---- HuggingFace provider ----
def try_huggingface(messages: List[Dict], model_url: str, hf_token: Optional[str] = None,
                     max_tokens: int = 800, temperature: float = 0.2) -> str:
    """
    HuggingFace Inference API is not fully chat-compatible across all models.
    We'll send the concatenated user content as 'inputs' for instruct models.
    model_url should be the full inference URL, e.g.:
      https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2
    If hf_token is provided, include Authorization header.
    """
    user_content = ""
    # Build a single prompt text from messages (system + user)
    # For instruct models, include system context first.
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "system":
            user_content += f"System: {content}\n\n"
        elif role == "user":
            user_content += f"User: {content}\n\n"
        else:
            user_content += f"{role.capitalize()}: {content}\n\n"

    payload = {
        "inputs": user_content,
        "parameters": {
            "max_new_tokens": max_tokens,
            "temperature": temperature,
        }
    }

    headers = {"Content-Type": "application/json"}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"

    resp = requests.post(model_url, json=payload, headers=headers, timeout=120)
    # HuggingFace returns 200 with either text or structured; handle common forms
    if resp.status_code != 200:
        raise RuntimeError(f"HuggingFace request failed: {resp.status_code} {resp.text}")

    j = resp.json()
    # Many HF models return dict with 'generated_text'; some return list of dicts
    if isinstance(j, dict) and "generated_text" in j:
        return j["generated_text"]
    if isinstance(j, list) and len(j) > 0 and isinstance(j[0], dict):
        # common format: [{"generated_text": "..."}]
        if "generated_text" in j[0]:
            return j[0]["generated_text"]
        # other models return plain text string inside list
        if isinstance(j[0].get("generated_text", None), str):
            return j[0]["generated_text"]
    # fallback: try to coerce to string
    if isinstance(j, str):
        return j
    return str(j)

# ---- Unified fallback function ----
def generate_with_fallback(messages: List[Dict],
                           model_preferences: List[Tuple[str, str]],
                           keys: Dict[str, Optional[str]],
                           hf_model_url: Optional[str] = None,
                           max_tokens: int = 800,
                           temperature: float = 0.2) -> str:
    """
    model_preferences: list like [("openai","gpt-4o-mini"), ("groq","mixtral-8x7b-32768"), ("huggingface","<model>")]
    keys: dict with provider keys: {"openai": key or None, "groq": key or None, "huggingface": token or None}
    hf_model_url: full HuggingFace Inference API URL (if using huggingface)
    Tries providers in order; raises RuntimeError if all fail.
    """
    last_exc = None
    for provider, model in model_preferences:
        try:
            if provider == "openai":
                api_key = keys.get("openai")
                if not api_key:
                    raise RuntimeError("OpenAI key not provided; skipping OpenAI.")
                return try_openai(messages, model=model, api_key=api_key, max_tokens=max_tokens, temperature=temperature)
            elif provider == "groq":
                api_key = keys.get("groq")
                if not api_key:
                    raise RuntimeError("Groq key not provided; skipping Groq.")
                return try_groq(messages, model=model, api_key=api_key, max_tokens=max_tokens, temperature=temperature)
            elif provider == "huggingface":
                # require model URL; token optional
                hf_token = keys.get("huggingface")
                if not hf_model_url:
                    raise RuntimeError("HuggingFace model URL not provided; skipping HuggingFace.")
                return try_huggingface(messages, model_url=hf_model_url, hf_token=hf_token, max_tokens=max_tokens, temperature=temperature)
            else:
                raise RuntimeError(f"Unknown provider: {provider}")
        except Exception as exc:
            last_exc = exc
            # log and continue to next provider
            print(f"[llm_client] Provider '{provider}' failed: {exc}. Falling back...")
            continue

    raise RuntimeError(f"All providers failed. Last error: {last_exc}")