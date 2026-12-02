"""Unified LiteLLM adapter with telemetry, retry, caching, and PII guard."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import litellm

from agoraiq.models import LLMCallTelemetry
from agoraiq.pii import redact_pii_text

SUPPORTED_API_KEY_ENV_VARS: tuple[str, ...] = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "DEEPSEEK_API_KEY",
    "LITELLM_API_KEY",
    "AGORAIQ_API_BASE",
    "OPENAI_API_BASE",
    "AGORAIQ_OAUTH_TOKEN",
    "GOOGLE_APPLICATION_CREDENTIALS",
)

_STANDARD_API_KEY_VARS: tuple[str, ...] = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "DEEPSEEK_API_KEY",
    "LITELLM_API_KEY",
)

# Approximate USD rates per 1M tokens (prompt, completion) for cost telemetry.
_MODEL_TOKEN_RATES_PER_M: dict[str, tuple[float, float]] = {
    "gemini": (0.15, 0.60),
    "vertex_ai": (0.15, 0.60),
    "openai": (0.15, 0.60),
    "anthropic": (0.80, 4.00),
    "openrouter": (0.20, 0.80),
    "deepseek": (0.27, 1.10),
}
_DEFAULT_TOKEN_RATES_PER_M: tuple[float, float] = (0.25, 1.00)

_CODE_FENCE_RE = re.compile(
    r"```(?:json)?\s*\n?(.*?)\n?\s*```",
    re.DOTALL | re.IGNORECASE,
)


def _has_env_key(env_var: str) -> bool:
    """Return True if an API key environment variable is non-whitespace."""
    return bool(os.environ.get(env_var, "").strip())


def resolve_endpoint_kwargs(
    *,
    api_base: str | None = None,
    oauth_token: str | None = None,
) -> dict[str, Any]:
    """Build optional LiteLLM kwargs for OAuth tokens or custom endpoints."""
    effective_base = (
        api_base
        or os.environ.get("AGORAIQ_API_BASE", "")
        or os.environ.get("OPENAI_API_BASE", "")
    ).strip()
    effective_token = (
        oauth_token or os.environ.get("AGORAIQ_OAUTH_TOKEN", "")
    ).strip()

    kwargs: dict[str, Any] = {}
    if effective_base:
        kwargs["api_base"] = effective_base
    if effective_token:
        kwargs["api_key"] = effective_token
    elif effective_base and not any(
        _has_env_key(var) for var in _STANDARD_API_KEY_VARS
    ):
        # Local OAuth proxies / custom endpoints (e.g., CPA / Ollama) often
        # require no static API key, while LiteLLM expects a non-empty api_key.
        kwargs["api_key"] = "oauth-proxy"
    return kwargs


_LIVE_MODEL_ENV_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("GEMINI_API_KEY", "GOOGLE_API_KEY"), "gemini/gemini-2.5-flash"),
    (("OPENAI_API_KEY",), "openai/gpt-4o-mini"),
    (("ANTHROPIC_API_KEY",), "anthropic/claude-3-5-haiku-latest"),
    (("OPENROUTER_API_KEY",), "openrouter/openai/gpt-4o-mini"),
    (("DEEPSEEK_API_KEY",), "deepseek/deepseek-chat"),
    (("LITELLM_API_KEY",), "openai/gpt-4o-mini"),
    (
        ("AGORAIQ_API_BASE", "OPENAI_API_BASE", "AGORAIQ_OAUTH_TOKEN"),
        "openai/gpt-4o-mini",
    ),
    (("GOOGLE_APPLICATION_CREDENTIALS",), "vertex_ai/gemini-2.5-flash"),
)


def detect_live_model() -> tuple[bool, str]:
    """Return (True, default_model) if any key, OAuth, or endpoint is set."""
    override = os.environ.get("AGORAIQ_MODEL", "").strip()
    for env_vars, default_model in _LIVE_MODEL_ENV_RULES:
        if any(_has_env_key(var) for var in env_vars):
            return True, override or default_model
    return False, ""


def _infer_provider(model: str) -> str:
    """Infer provider name from a LiteLLM model string."""
    cleaned = model.strip().lower()
    if not cleaned or cleaned == "offline":
        return "offline"
    if "/" in cleaned:
        prefix = cleaned.split("/", 1)[0].strip()
        return prefix or "litellm"
    if cleaned.startswith(("gpt-", "o1-", "o3-", "o4-")):
        return "openai"
    if cleaned.startswith("claude-"):
        return "anthropic"
    if cleaned.startswith("gemini-"):
        return "gemini"
    if cleaned.startswith("deepseek-"):
        return "deepseek"
    return "litellm"


def _estimate_cost_usd(
    model: str, prompt_tokens: int, completion_tokens: int
) -> float:
    """Estimate non-negative USD cost from provider token rates."""
    provider = _infer_provider(model)
    prompt_rate, completion_rate = _MODEL_TOKEN_RATES_PER_M.get(
        provider, _DEFAULT_TOKEN_RATES_PER_M
    )
    cost = (
        (max(0, prompt_tokens) * prompt_rate)
        + (max(0, completion_tokens) * completion_rate)
    ) / 1_000_000.0
    return round(max(0.0, cost), 8)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from raw, fenced, or prose text."""
    if not isinstance(raw_text, str):
        raise ValueError("LLM response content must be a string.")
    stripped = raw_text.strip()
    if not stripped:
        raise ValueError("LLM response content is empty.")

    try:
        direct = json.loads(stripped)
    except json.JSONDecodeError:
        pass
    else:
        if not isinstance(direct, dict):
            raise ValueError("LLM JSON response must be a JSON object.")
        return direct

    saw_non_object_json = False
    for fence_match in _CODE_FENCE_RE.finditer(stripped):
        candidate = fence_match.group(1).strip()
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
        saw_non_object_json = True

    decoder = json.JSONDecoder()
    idx = stripped.find("{")
    while idx != -1:
        try:
            parsed, _ = decoder.raw_decode(stripped, idx)
        except json.JSONDecodeError:
            idx = stripped.find("{", idx + 1)
            continue
        if isinstance(parsed, dict):
            return parsed
        idx = stripped.find("{", idx + 1)

    if saw_non_object_json:
        raise ValueError("LLM JSON response must be a JSON object.")
    raise ValueError("No valid JSON object found in LLM response.")


def _redact_nested_value(
    value: Any, *, preserve_role: bool = False
) -> tuple[Any, int]:
    """Recursively redact PII across nested strings, lists, and dicts."""
    if isinstance(value, str):
        clean_text, counts = redact_pii_text(value)
        return clean_text, sum(counts.values())
    if isinstance(value, (list, tuple)):
        total = 0
        cleaned_items: list[Any] = []
        for item in value:
            clean_item, count = _redact_nested_value(item)
            total += count
            cleaned_items.append(clean_item)
        if isinstance(value, tuple):
            return tuple(cleaned_items), total
        return cleaned_items, total
    if isinstance(value, dict):
        total = 0
        cleaned_dict: dict[Any, Any] = {}
        for key, val in value.items():
            if preserve_role and key == "role":
                cleaned_dict[key] = val
                continue
            if isinstance(key, str):
                clean_key, key_counts = redact_pii_text(key)
                total += sum(key_counts.values())
            else:
                clean_key = key
            clean_val, val_count = _redact_nested_value(val)
            total += val_count
            cleaned_dict[clean_key] = clean_val
        return cleaned_dict, total
    return value, 0


def _sanitize_messages(
    messages: list[dict[str, Any]], *, strict_pii_reject: bool
) -> list[dict[str, Any]]:
    """Redact or reject raw PII in outbound chat message fields."""
    sanitized_messages: list[dict[str, Any]] = []
    total_redactions = 0
    for msg in messages:
        msg_copy = copy.deepcopy(msg)
        cleaned_msg, count = _redact_nested_value(
            msg_copy, preserve_role=True
        )
        total_redactions += count
        if strict_pii_reject and total_redactions > 0:
            raise ValueError("Raw PII detected in outbound LLM messages.")
        sanitized_messages.append(cleaned_msg)
    return sanitized_messages


def _safe_nonneg_int(value: Any) -> int:
    """Return value if it is a genuine non-negative int (not bool/MagicMock)."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return 0


def _extract_token_counts(response: Any) -> tuple[int, int]:
    """Safely extract (prompt_tokens, completion_tokens) from a response."""
    usage = (
        response.get("usage")
        if isinstance(response, dict)
        else getattr(response, "usage", None)
    )
    if usage is None:
        return 0, 0
    if isinstance(usage, dict):
        p_tok = _safe_nonneg_int(usage.get("prompt_tokens", 0))
        c_tok = _safe_nonneg_int(usage.get("completion_tokens", 0))
        return p_tok, c_tok
    p_tok = _safe_nonneg_int(getattr(usage, "prompt_tokens", 0))
    c_tok = _safe_nonneg_int(getattr(usage, "completion_tokens", 0))
    return p_tok, c_tok


def _extract_message_content(response: Any) -> str:
    """Extract the assistant message text from a LiteLLM response object."""
    choices = (
        response.get("choices")
        if isinstance(response, dict)
        else getattr(response, "choices", None)
    )
    if not choices:
        raise ValueError("LLM response contained no choices.")
    first = choices[0]
    message = (
        first.get("message")
        if isinstance(first, dict)
        else getattr(first, "message", None)
    )
    if message is None:
        raise ValueError("LLM response choice contained no message.")
    content = (
        message.get("content")
        if isinstance(message, dict)
        else getattr(message, "content", None)
    )
    if not isinstance(content, str) or not content.strip():
        raise ValueError("LLM response message content was empty.")
    return content


class LLMClient:
    """Centralized LiteLLM JSON client with retry, cache, and telemetry."""

    def __init__(
        self,
        *,
        default_model: str | None = None,
        api_base: str | None = None,
        oauth_token: str | None = None,
        max_retries: int = 2,
        backoff_seconds: float = 0.0,
        cache_dir: Path | str | None = None,
        strict_pii_reject: bool = False,
    ) -> None:
        """Configure retries, optional disk cache, and PII safety policy."""
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0.")
        if backoff_seconds < 0.0:
            raise ValueError("backoff_seconds must be >= 0.0.")

        self.default_model = default_model
        self.api_base = api_base.strip() if isinstance(api_base, str) else None
        self.oauth_token = (
            oauth_token.strip() if isinstance(oauth_token, str) else None
        )
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.cache_dir: Path | None = (
            Path(cache_dir) if cache_dir is not None else None
        )
        self.strict_pii_reject = strict_pii_reject
        self._memory_cache: dict[str, dict[str, Any]] = {}
        self.telemetry_history: list[LLMCallTelemetry] = []

    def _cache_file_path(self, cache_key: str) -> Path:
        """Return deterministic file path for a cache key."""
        assert self.cache_dir is not None
        digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()
        return self.cache_dir / f"{digest}.json"

    def _read_cache(self, cache_key: str) -> dict[str, Any] | None:
        """Look up cached JSON payload in memory or optional cache_dir."""
        if cache_key in self._memory_cache:
            return copy.deepcopy(self._memory_cache[cache_key])
        if self.cache_dir is not None:
            path = self._cache_file_path(cache_key)
            if path.is_file():
                try:
                    loaded = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        self._memory_cache[cache_key] = copy.deepcopy(loaded)
                        return loaded
                except (OSError, json.JSONDecodeError):
                    return None
        return None

    def _write_cache(self, cache_key: str, payload: dict[str, Any]) -> None:
        """Store a parsed JSON object in memory and optional disk cache."""
        self._memory_cache[cache_key] = copy.deepcopy(payload)
        if self.cache_dir is not None:
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                path = self._cache_file_path(cache_key)
                path.write_text(
                    json.dumps(payload, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
            except OSError:
                pass

    def _record_telemetry(
        self, telemetry: LLMCallTelemetry
    ) -> LLMCallTelemetry:
        """Append telemetry entry to client history and return it."""
        self.telemetry_history.append(telemetry)
        return telemetry

    def _finish_telemetry(
        self,
        *,
        started_at: float,
        provider: str,
        model: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        estimated_cost_usd: float = 0.0,
        used_fallback: bool = False,
        cached: bool = False,
        error: str | None = None,
    ) -> LLMCallTelemetry:
        """Build, record, and return a telemetry entry from start time."""
        elapsed_ms = round((time.perf_counter() - started_at) * 1000.0, 3)
        return self._record_telemetry(
            LLMCallTelemetry(
                provider=provider,
                model=model,
                latency_ms=max(0.0, elapsed_ms),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                estimated_cost_usd=estimated_cost_usd,
                used_fallback=used_fallback,
                cached=cached,
                error=error,
            )
        )

    def _resolve_live_target(self) -> tuple[bool, str, dict[str, Any]]:
        """Detect live credentials/endpoints and return default model."""
        has_key, detected_model = detect_live_model()
        endpoint_kwargs = resolve_endpoint_kwargs(
            api_base=self.api_base, oauth_token=self.oauth_token
        )
        if not has_key and endpoint_kwargs:
            has_key = True
            detected_model = (
                os.environ.get("AGORAIQ_MODEL", "").strip()
                or "openai/gpt-4o-mini"
            )
        return has_key, detected_model, endpoint_kwargs

    @staticmethod
    def _build_scoped_cache_key(
        active_model: str,
        cache_key: str | None,
        endpoint_kwargs: dict[str, Any],
    ) -> str | None:
        """Return model- and endpoint-scoped cache key, or None if uncached."""
        if cache_key is None:
            return None
        base_scope = endpoint_kwargs.get("api_base", "")
        if base_scope:
            return f"{base_scope}::{active_model}::{cache_key}"
        return f"{active_model}::{cache_key}"

    def _execute_with_retries(
        self,
        *,
        call_fn: Callable[..., Any],
        active_model: str,
        safe_messages: list[dict[str, Any]],
        temperature: float,
        endpoint_kwargs: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, int, int, str | None]:
        """Run provider completion with exponential backoff retries."""
        attempts = 1 + self.max_retries
        last_error: str | None = None
        for attempt in range(attempts):
            try:
                response = call_fn(
                    model=active_model,
                    messages=safe_messages,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                    **endpoint_kwargs,
                )
                raw_content = _extract_message_content(response)
                parsed = extract_json_object(raw_content)
                prompt_tokens, completion_tokens = _extract_token_counts(
                    response
                )
                return parsed, prompt_tokens, completion_tokens, None
            except (json.JSONDecodeError, ValueError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                break
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < attempts - 1 and self.backoff_seconds > 0.0:
                    time.sleep(self.backoff_seconds * (2**attempt))
        return None, 0, 0, last_error or "LLM completion failed."

    def complete_json(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        temperature: float = 0.0,
        force_offline: bool = False,
        cache_key: str | None = None,
        completion_fn: Callable[..., Any] | None = None,
    ) -> tuple[dict[str, Any] | None, LLMCallTelemetry]:
        """Execute a JSON-structured LLM completion with telemetry & fallback.

        Never leaks raw PII to external providers. Returns ``(None, telemetry)``
        with ``used_fallback=True`` when offline, missing credentials, or when
        the provider fails or returns malformed JSON.
        """
        t0 = time.perf_counter()
        fallback_model = model or self.default_model or "offline"

        if force_offline:
            return None, self._finish_telemetry(
                started_at=t0,
                provider="offline",
                model=fallback_model,
                used_fallback=True,
            )

        has_key, detected_model, endpoint_kwargs = self._resolve_live_target()
        if not has_key:
            return None, self._finish_telemetry(
                started_at=t0,
                provider="offline",
                model=fallback_model,
                used_fallback=True,
                error="No supported LLM API key configured.",
            )

        safe_messages = _sanitize_messages(
            messages, strict_pii_reject=self.strict_pii_reject
        )
        active_model = model or self.default_model or detected_model
        provider = _infer_provider(active_model)
        scoped_cache_key = self._build_scoped_cache_key(
            active_model, cache_key, endpoint_kwargs
        )
        if scoped_cache_key is not None:
            cached_payload = self._read_cache(scoped_cache_key)
            if cached_payload is not None:
                return cached_payload, self._finish_telemetry(
                    started_at=t0,
                    provider=provider,
                    model=active_model,
                    cached=True,
                )

        call_fn = (
            completion_fn if completion_fn is not None else litellm.completion
        )
        parsed, prompt_tokens, completion_tokens, last_error = (
            self._execute_with_retries(
                call_fn=call_fn,
                active_model=active_model,
                safe_messages=safe_messages,
                temperature=temperature,
                endpoint_kwargs=endpoint_kwargs,
            )
        )
        if parsed is not None:
            cost = _estimate_cost_usd(
                active_model, prompt_tokens, completion_tokens
            )
            if scoped_cache_key is not None:
                self._write_cache(scoped_cache_key, parsed)
            return parsed, self._finish_telemetry(
                started_at=t0,
                provider=provider,
                model=active_model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                estimated_cost_usd=cost,
            )

        return None, self._finish_telemetry(
            started_at=t0,
            provider=provider,
            model=active_model,
            used_fallback=True,
            error=last_error,
        )
