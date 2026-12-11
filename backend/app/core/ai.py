"""Calls to Google Gemini and Groq.

The API keys stay on the server: they are never sent to the browser and never written to the log.
Every function raises AIError (with a message that is safe to show) when something goes wrong, so each
feature can fall back to a simpler answer instead of failing.
"""
import base64
import json
import logging
import re
import time

import httpx

from .config import settings

log = logging.getLogger("uvicorn.error")
TIMEOUT = 60


class AIError(Exception):
    """`message` is safe to show to any user. `detail` is the service's own text, for admins only."""

    def __init__(self, message: str, status: int = 502, detail: str = ""):
        super().__init__(message)
        self.message = message
        self.status = status
        self.detail = detail


def gemini_enabled() -> bool:
    return bool(settings.gemini_api_key)


def groq_enabled() -> bool:
    return bool(settings.groq_api_key)


def _redact(text: str) -> str:
    for secret in (settings.gemini_api_key, settings.groq_api_key):
        if secret:
            text = text.replace(secret, "<key>")
    return text


def _service_message(response: httpx.Response) -> str:
    try:
        error = response.json().get("error")
        text = error.get("message", "") if isinstance(error, dict) else str(error or "")
    except (ValueError, AttributeError):
        text = response.text
    return _redact(text.strip())[:300]


def _send(service: str, url: str, headers: dict, payload: dict) -> dict:
    try:
        response = httpx.post(url, headers=headers, json=payload, timeout=TIMEOUT)
        if response.status_code in (503, 504):  # "high demand" is usually over within seconds: try once more
            log.warning("%s answered %s, trying once more", service, response.status_code)
            time.sleep(2)
            response = httpx.post(url, headers=headers, json=payload, timeout=TIMEOUT)
    except httpx.HTTPError as error:
        # the error text can contain the address, so only its type is logged
        log.warning("%s request failed: %s", service, type(error).__name__)
        raise AIError(f"The {service} AI service could not be reached.", 502) from None
    if response.status_code >= 400:
        detail = _service_message(response)
        log.warning("%s answered %s: %s", service, response.status_code, detail[:150])
        if response.status_code == 429:
            raise AIError("The AI service is busy or its free limit has been used. Please try again in a minute.", 429, detail)
        if response.status_code in (401, 403):
            raise AIError(f"The {service} API key was rejected. Check it in the .env file.", 502, detail)
        raise AIError("The AI service could not answer this request.", 502, detail)
    try:
        return response.json()
    except ValueError:
        raise AIError("The AI service sent an unreadable answer.", 502) from None


def parse_json(text: str):
    """Reads JSON from a model answer, even when it is wrapped in a code fence or has text around it."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except ValueError:
                pass
    raise AIError("The AI answered in a format that could not be read. Please try again.", 502)


# ---------------- Gemini ----------------
def _gemini_text(data: dict) -> str:
    if data.get("status") in ("failed", "cancelled"):
        raise AIError("The AI service could not complete the answer.", 502, _redact(str(data.get("errors") or ""))[:300])
    block = (data.get("promptFeedback") or {}).get("blockReason")
    if block:
        raise AIError("The AI safety filter blocked this request.", 422, str(block))
    texts = []
    for step in data.get("steps") or []:  # the current "interactions" answer
        if step.get("type") == "model_output":
            texts += [c.get("text", "") for c in step.get("content") or [] if c.get("type") == "text"]
    if not texts:  # the older "generateContent" answer
        for candidate in (data.get("candidates") or [])[:1]:
            texts += [p["text"] for p in (candidate.get("content") or {}).get("parts") or [] if "text" in p]
    text = "".join(texts).strip()
    if not text:
        raise AIError("The AI service returned an empty answer.", 502)
    return text


def gemini(system: str, prompt: str, *, json_output: bool = False, images: list[tuple[str, bytes]] | None = None,
           max_tokens: int = 2500):
    """Asks Gemini. `images` is a list of (mime type, bytes). Returns text, or parsed JSON with json_output."""
    if not gemini_enabled():
        raise AIError("Gemini is not set up yet (GEMINI_API_KEY is empty).", 503)
    base, model = settings.gemini_base_url.rstrip("/"), settings.gemini_model
    headers = {"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"}
    encoded = [(mime, base64.b64encode(data).decode()) for mime, data in images or []]
    if settings.gemini_api_style == "generatecontent":  # the older, still supported, request style
        url = f"{base}/models/{model}:generateContent"
        parts = [{"text": prompt}] + [{"inlineData": {"mimeType": m, "data": d}} for m, d in encoded]
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"maxOutputTokens": max_tokens}}
        if json_output:
            body["generationConfig"]["responseMimeType"] = "application/json"
    else:
        url = f"{base}/interactions"
        if settings.gemini_api_revision:
            headers["Api-Revision"] = settings.gemini_api_revision
        content = [{"type": "text", "text": prompt}] + [{"type": "image", "mime_type": m, "data": d} for m, d in encoded]
        body = {"model": model, "system_instruction": system, "input": content if encoded else prompt,
                "generation_config": {"max_output_tokens": max_tokens}, "store": False}  # store=False: Google keeps no chat history
        if json_output:
            body["response_format"] = {"type": "text", "mime_type": "application/json"}
    text = _gemini_text(_send("Gemini", url, headers, body))
    return parse_json(text) if json_output else text


# ---------------- Groq ----------------
def groq(system: str, prompt: str, *, json_output: bool = False, max_tokens: int = 1500):
    """Asks Groq (an OpenAI-compatible service). Returns text, or parsed JSON with json_output."""
    if not groq_enabled():
        raise AIError("Groq is not set up yet (GROQ_API_KEY is empty).", 503)
    if json_output and "json" not in system.lower():
        system += "\nReply with JSON only."  # Groq's JSON mode needs the word JSON in the prompt
    body = {"model": settings.groq_model, "temperature": 0.4, "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    if json_output:
        body["response_format"] = {"type": "json_object"}
    data = _send("Groq", f"{settings.groq_base_url.rstrip('/')}/chat/completions",
                 {"Authorization": f"Bearer {settings.groq_api_key}", "Content-Type": "application/json"}, body)
    try:
        text = (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError):
        raise AIError("The AI service sent an unreadable answer.", 502) from None
    if not text:
        raise AIError("The AI service returned an empty answer.", 502)
    return parse_json(text) if json_output else text
