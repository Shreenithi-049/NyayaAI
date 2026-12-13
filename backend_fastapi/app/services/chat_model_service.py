import json
from time import sleep

import httpx
from loguru import logger
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings


class ChatModelUnavailable(Exception):
    pass


class ChatModelThrottled(ChatModelUnavailable):
    pass


class ChatModelOverloaded(ChatModelUnavailable):
    pass


class ChatModelQuotaExceeded(ChatModelUnavailable):
    pass


_QUOTA_ERRORS = {
    "insufficient_quota",
    "billing_hard_limit_reached",
    "credit_balance_exhausted",
    "organization_spend_limit_exceeded",
    "project_spend_limit_exceeded",
    "api_key_spend_limit_exceeded",
    "organization_usage_limit_exceeded",
    "usage_limit_exceeded",
}


def _raise_rate_limit(response: httpx.Response) -> None:
    try:
        error = response.json().get("error", {})
        quota_error = any(error.get(field) in _QUOTA_ERRORS for field in ("code", "type"))
    except (ValueError, AttributeError, TypeError):
        quota_error = False
    if quota_error:
        raise ChatModelQuotaExceeded
    raise ChatModelThrottled


def _generate_gemini_output(
    settings: Settings, instructions: str, data: dict, output_type: type[BaseModel], max_tokens: int
) -> BaseModel:
    api_key = settings.GEMINI_API_KEY.get_secret_value()
    if not api_key:
        raise ChatModelUnavailable

    model = settings.CITIZEN_CHAT_MODEL or "gemini-3.8-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"x-goog-api-key": api_key}
    payload = {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(data, ensure_ascii=False)}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
            "responseJsonSchema": output_type.model_json_schema(),
            "thinkingConfig": {"thinkingLevel": "LOW"},
        },
    }
    timeout = httpx.Timeout(settings.CITIZEN_CHAT_TIMEOUT_SECONDS, connect=5.0)
    response = httpx.post(url, headers=headers, json=payload, timeout=timeout)
    if response.status_code == 503:
        retry_after = response.headers.get("Retry-After", "1").strip()
        if retry_after in {"0", "1", "2"}:
            sleep(max(1, int(retry_after)))
            response = httpx.post(url, headers=headers, json=payload, timeout=timeout)
        if response.status_code == 503:
            raise ChatModelOverloaded
    if response.status_code == 429:
        _raise_rate_limit(response)
    response.raise_for_status()
    for candidate in response.json().get("candidates", []):
        if candidate.get("finishReason") == "STOP":
            parts = candidate.get("content", {}).get("parts", [])
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            if text:
                return output_type.model_validate_json(text)
    logger.warning("Gemini chat returned no completed structured candidate")
    raise ChatModelUnavailable


def generate_chat_output(
    instructions: str, data: dict, output_type: type[BaseModel], max_tokens: int
) -> BaseModel:
    settings = get_settings()
    try:
        if settings.CITIZEN_CHAT_PROVIDER == "gemini":
            return _generate_gemini_output(settings, instructions, data, output_type, max_tokens)
        if not settings.OPENAI_API_KEY.get_secret_value():
            raise ChatModelUnavailable
        response = httpx.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.get_secret_value()}"},
            json={
                "model": settings.CITIZEN_CHAT_MODEL or "gpt-6.1-terra",
                "store": False,
                "instructions": instructions,
                "input": json.dumps(data, ensure_ascii=False),
                "max_output_tokens": max_tokens,
                "text": {"format": {
                    "type": "json_schema",
                    "name": output_type.__name__,
                    "strict": True,
                    "schema": output_type.model_json_schema(),
                }},
            },
            timeout=httpx.Timeout(settings.CITIZEN_CHAT_TIMEOUT_SECONDS, connect=5.0),
        )
        if response.status_code == 429:
            _raise_rate_limit(response)
        response.raise_for_status()
        result = response.json()
        if result.get("status") != "completed":
            raise ChatModelUnavailable
        for item in result.get("output", []):
            if item.get("type") == "message":
                for part in item.get("content", []):
                    if part.get("type") == "output_text":
                        return output_type.model_validate_json(part["text"])
    except httpx.HTTPStatusError as error:
        logger.warning("Citizen chat provider {} returned HTTP {}", settings.CITIZEN_CHAT_PROVIDER, error.response.status_code)
        raise ChatModelUnavailable from None
    except (httpx.HTTPError, ValidationError, ValueError, TypeError, KeyError, AttributeError) as error:
        logger.warning("Citizen chat provider {} failed ({})", settings.CITIZEN_CHAT_PROVIDER, type(error).__name__)
        raise ChatModelUnavailable from None
    raise ChatModelUnavailable
