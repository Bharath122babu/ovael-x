"""Central model gateway and bounded provider HTTP I/O."""

from __future__ import annotations

import asyncio
import json
import httpx
import re
import time
from dataclasses import dataclass
from typing import Any, Literal
from threading import Lock
from contextvars import ContextVar
from collections import OrderedDict
from ..config import Settings
from .contracts import time_left

JSON_RESPONSE = ContextVar('ovael_provider_json_response', default=False)


async def _request(endpoint,headers,body,seconds):
    async with asyncio.timeout(seconds):
        async with httpx.AsyncClient(timeout=httpx.Timeout(seconds),follow_redirects=False) as client:
            async with client.stream('POST',endpoint,headers=headers,json=body) as response:
                response.raise_for_status()
                data=bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data)>256000:
                        raise ValueError('Provider response exceeds the allowed size')
                return json.loads(data)


def bounded_request(endpoint,headers,body,seconds):
    if seconds<=0:
        raise TimeoutError('Provider deadline elapsed')
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_request(endpoint,headers,body,seconds))
    raise ValueError('Synchronous model work must run in a worker thread')


class ModelUnavailable(RuntimeError):
    # ``retryable`` marks failures another model could avoid (overload, rate
    # limit, unknown model, transport). Auth, budget and request errors are not.
    def __init__(self, message: str = "", *, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


_FALLBACK_STATUSES = frozenset({404, 408, 429, 500, 502, 503, 504})


@dataclass(slots=True)
class ModelReply:
    text: str
    model: str
    provider: str
    raw: dict[str, Any] | None = None
    latency_ms: int | None = None


ModelRoute = Literal["teaching", "generation", "validation", "summarization", "planning", "rerank"]


class ModelGateway:
    """Central provider gateway for OVAEL.

    The decision and teaching layers never speak directly to providers.  The hackathon
    default can be Xiaomi MiMo via an OpenAI-compatible endpoint, while the old
    tutor/local/supervisor configuration remains supported for compatibility.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        self.timeout = httpx.Timeout(settings.request_timeout_seconds)
        self._circuit_lock = Lock()
        self._consecutive_failures = 0
        self._circuit_open_until = 0.0
        self._root_routes = OrderedDict()

    def _circuit_check(self) -> None:
        with self._circuit_lock:
            if self._circuit_open_until > time.monotonic():
                raise ModelUnavailable("Model provider circuit is temporarily open")
            if self._circuit_open_until:
                self._circuit_open_until = 0.0
                self._consecutive_failures = 0

    def _circuit_success(self) -> None:
        with self._circuit_lock:
            self._consecutive_failures = 0
            self._circuit_open_until = 0.0

    def _circuit_failure(self) -> None:
        with self._circuit_lock:
            self._consecutive_failures += 1
            if self._consecutive_failures >= 5:
                self._circuit_open_until = time.monotonic() + 30.0

    @property
    def mimo_available(self) -> bool:
        if self.settings.production and not self.settings.live_models_enabled:
            return False
        return bool(self.settings.mimo_base_url and self.settings.mimo_model and self.settings.mimo_api_key)

    @property
    def gemini_available(self) -> bool:
        if self.settings.production and not self.settings.live_models_enabled:
            return False
        return bool(self.settings.gemini_base_url and self.settings.gemini_model and self.settings.gemini_api_key)

    @property
    def tutor_available(self) -> bool:
        if self.settings.production and not self.settings.live_models_enabled:
            return False
        return self.gemini_available or self.mimo_available or bool(self.settings.tutor_url and self.settings.tutor_model)

    @property
    def local_available(self) -> bool:
        if self.settings.production and not self.settings.live_models_enabled:
            return False
        return bool(self.settings.local_model_url and self.settings.local_model_name)

    @property
    def supervisor_available(self) -> bool:
        if self.settings.production and not self.settings.live_models_enabled:
            return False
        return bool(self.settings.supervisor_url and self.settings.supervisor_model)

    def route_chat(
        self,
        route: ModelRoute,
        *,
        system: str,
        user: str,
        temperature: float = 0.2,
        max_tokens: int = 900,
    ) -> ModelReply:
        # MiMo is the release default when configured.  A distinct supervisor may
        # still be used for validation/planning if explicitly provided.
        if route in {"validation", "planning"} and self.supervisor_available:
            return self.supervisor_chat(
                system=system, user=user, temperature=0.0, max_tokens=max_tokens
            )
        if self.gemini_available:
            return self._gemini_chat(system=system, user=user, temperature=temperature, max_tokens=max_tokens)
        if self.settings.tutor_url and self.settings.tutor_url.startswith("https://openrouter.ai/") and self.settings.tutor_model:
            return self.tutor_chat(system=system, user=user, temperature=temperature, max_tokens=max_tokens)
        if self.mimo_available:
            return self._chat(
                base_url=self.settings.mimo_base_url or "",
                api_key=self.settings.mimo_api_key,
                model=self.settings.mimo_model or "",
                system=system,
                user=user,
                temperature=temperature,
                max_tokens=max_tokens,
                provider="xiaomi_mimo",
                api_key_header=True,
            )
        return self.tutor_chat(
            system=system, user=user, temperature=temperature, max_tokens=max_tokens
        )

    @property
    def planning_available(self) -> bool:
        return self.local_available or self.supervisor_available or self.tutor_available

    def planning_json(self, *, system: str, payload: dict, max_tokens=1200, temperature=0):
        """Availability and dispatch share one route; never retry another provider."""
        if self.local_available:
            return self.local_json(system=system, payload=payload, max_tokens=max_tokens, temperature=temperature)
        return self.route_json('planning', system=system, payload=payload, max_tokens=max_tokens, temperature=temperature)

    def route_json(
        self,
        route: ModelRoute,
        *,
        system: str,
        payload: dict[str, Any],
        max_tokens: int = 1200,
        temperature: float = 0.1,
    ) -> dict[str, Any]:
        token = JSON_RESPONSE.set(True)
        try:
            reply = self.route_chat(
                route, system=system, user=json.dumps(payload, ensure_ascii=False),
                temperature=temperature, max_tokens=max_tokens,
            )
        finally:
            JSON_RESPONSE.reset(token)
        parsed = self._extract_json(reply.text)
        if not isinstance(parsed, dict):
            raise ModelUnavailable(f"{route} model did not return a JSON object")
        return parsed

    def tutor_chat(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.2,
        max_tokens: int = 700,
    ) -> ModelReply:
        if self.gemini_available or (self.mimo_available and not (self.settings.tutor_url and self.settings.tutor_url.startswith("https://openrouter.ai/") and self.settings.tutor_model)):
            return self.route_chat(
                "teaching", system=system, user=user, temperature=temperature, max_tokens=max_tokens
            )
        if not (self.settings.tutor_url and self.settings.tutor_model):
            raise ModelUnavailable("Tutor API endpoint is not configured")
        candidates = list(dict.fromkeys((self.settings.tutor_model, *self.settings.tutor_fallback_models[:2])))
        from .budget import ACTIVE_ROOT, ACTIVE_BUDGET
        active = ACTIVE_ROOT.get()
        route_key = (id(active[0]), active[1], self.settings.tutor_url, tuple(candidates)) if active else None
        with self._circuit_lock:
            preferred = self._root_routes.get(route_key)
        if preferred in candidates:
            candidates.remove(preferred)
            candidates.insert(0, preferred)
        for index, candidate in enumerate(candidates):
            if index and active:
                budget = ACTIVE_BUDGET.get()
                root = budget
                while root is not None and root._parent is not None:
                    root = root._parent
                if (root is None or (root.ledger, root.root_id) != active
                        or not budget.take('provider.fallback', route='generation')):
                    raise ModelUnavailable('No shared budget remains for a fallback request')
            try:
                # Each attempt enters _chat and reserves another root-ledger call.
                # Budget/deadline, authentication and invalid-output failures stop.
                reply = self._chat(
                    base_url=self.settings.tutor_url, api_key=self.settings.tutor_api_key,
                    model=candidate, system=system, user=user, temperature=temperature,
                    max_tokens=max_tokens, provider="tutor_api",
                )
                if route_key:
                    with self._circuit_lock:
                        self._root_routes[route_key] = candidate
                        self._root_routes.move_to_end(route_key)
                        if len(self._root_routes) > 256:
                            self._root_routes.popitem(last=False)
                return reply
            except ModelUnavailable as exc:
                cause = exc.__cause__
                retryable = isinstance(cause, httpx.HTTPStatusError) and cause.response.status_code in {404, 429, 500, 502, 503, 504}
                if not retryable or index == len(candidates) - 1:
                    raise
        raise ModelUnavailable('No configured tutor model is available')

    def _gemini_chat(self, *, system: str, user: str, temperature: float, max_tokens: int) -> ModelReply:
        """Main Gemini model, then the fallback model once if the failure is retryable.

        The fallback is a separate provider request: under a shared budget it must
        claim its own reserved slot, so it is never hidden spend.
        """
        models = [self.settings.gemini_model or ""]
        fallback = self.settings.gemini_fallback_model
        if fallback and fallback != models[0]:
            models.append(fallback)
        for index, model in enumerate(models):
            try:
                return self._chat(
                    base_url=self.settings.gemini_base_url or "",
                    api_key=self.settings.gemini_api_key,
                    model=model,
                    system=system,
                    user=user,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    provider="google_gemini",
                )
            except ModelUnavailable as exc:
                if index + 1 >= len(models) or not exc.retryable:
                    raise
        raise ModelUnavailable("Gemini model is not configured")

    def local_chat(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.2,
        max_tokens: int = 700,
    ) -> ModelReply:
        if not self.local_available:
            raise ModelUnavailable("Local model endpoint is not configured")
        return self._chat(
            base_url=self.settings.local_model_url or "",
            api_key=self.settings.local_model_api_key,
            model=self.settings.local_model_name,
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=max_tokens,
            provider="local",
        )

    def supervisor_chat(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 900,
    ) -> ModelReply:
        if not self.supervisor_available:
            raise ModelUnavailable("Supervisor endpoint is not configured")
        return self._chat(
            base_url=self.settings.supervisor_url or "",
            api_key=self.settings.supervisor_api_key,
            model=self.settings.supervisor_model or "",
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=max_tokens,
            provider="supervisor",
        )

    def local_json(
        self, *, system: str, payload: dict[str, Any], max_tokens: int = 900, temperature: float = 0.1
    ) -> dict[str, Any]:
        """Structured local-model call used only as a bounded fallback tier."""
        reply = self.local_chat(
            system=system,
            user=json.dumps(payload, ensure_ascii=False),
            temperature=temperature,
            max_tokens=max_tokens,
        )
        parsed = self._extract_json(reply.text)
        if not isinstance(parsed, dict):
            raise ModelUnavailable("Local model did not return a JSON object")
        return parsed

    def supervisor_json(
        self, *, system: str, payload: dict[str, Any], max_tokens: int = 900
    ) -> dict[str, Any]:
        reply = self.supervisor_chat(
            system=system,
            user=json.dumps(payload, ensure_ascii=False),
            temperature=0.0,
            max_tokens=max_tokens,
        )
        parsed = self._extract_json(reply.text)
        if not isinstance(parsed, dict):
            raise ModelUnavailable("Supervisor did not return a JSON object")
        return parsed

    def _chat(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        provider: str,
        api_key_header: bool = False,
    ) -> ModelReply:
        from .budget import ACTIVE_ROOT, BudgetDenied
        active = ACTIVE_ROOT.get()
        if self.settings.production and not self.settings.live_models_enabled:
            raise ModelUnavailable('Live provider spending is disabled for this deployment')
        if self.settings.production and active is None:
            raise ModelUnavailable('Production model calls require an authorized shared budget')
        if len((system + user).encode('utf-8')) + 128 > self.settings.model_input_token_limit:
            raise ModelUnavailable('Model input exceeds the configured conservative token bound')
        max_tokens = min(max_tokens, self.settings.model_output_token_limit)
        self._circuit_check()
        endpoint = self._endpoint(base_url, "chat/completions")
        headers = {"Content-Type": "application/json"}
        if api_key:
            if api_key_header:
                headers["api-key"] = api_key
            else:
                headers["Authorization"] = f"Bearer {api_key}"
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": max(0.0, min(2.0, temperature)),
            "max_completion_tokens": max_tokens,
        }
        if JSON_RESPONSE.get():
            body['response_format'] = {'type': 'json_object'}
        if provider != "xiaomi_mimo":
            body["max_tokens"] = body.pop("max_completion_tokens")

        started = time.perf_counter()
        remaining = time_left()
        if remaining is not None and remaining <= 0.0:
            raise ModelUnavailable("Worker deadline elapsed before provider call")
        timeout = self.timeout if remaining is None else httpx.Timeout(min(self.settings.request_timeout_seconds, max(0.01, remaining)))
        # One gateway invocation sends exactly one provider request. The caller
        # owns retry policy and must reserve a fresh semantic-budget slot before
        # retrying; hidden transport retries cannot spend unrecorded calls.
        reservation = None
        try:
            if active is not None:
                ledger, root_id = active
                reservation, root_deadline = ledger.begin_request(root_id)
                seconds = min(self.settings.request_timeout_seconds, root_deadline - time.time())
                if remaining is not None:
                    seconds = min(seconds, remaining)
                data = bounded_request(endpoint, headers, body, seconds)
            else:
                with httpx.Client(timeout=timeout) as client:
                    response = client.post(endpoint, headers=headers, json=body)
                    response.raise_for_status()
                    data = response.json()
        except httpx.HTTPStatusError as exc:
            self._circuit_failure()
            status = exc.response.status_code
            raise ModelUnavailable(
                f"{provider} model request failed with HTTP {status}", retryable=status in _FALLBACK_STATUSES
            ) from exc
        except (httpx.TransportError, TimeoutError) as exc:
            self._circuit_failure()
            raise ModelUnavailable(f"{provider} model call failed", retryable=True) from exc
        except (ValueError, BudgetDenied) as exc:
            self._circuit_failure()
            raise ModelUnavailable(f"{provider} model call failed") from exc

        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            self._circuit_failure()
            raise ModelUnavailable(f"{provider} model returned an unexpected response shape", retryable=True) from exc
        if not isinstance(text, str) or not text.strip():
            self._circuit_failure()
            raise ModelUnavailable(f"{provider} model returned an empty response", retryable=True)
        if active is not None and reservation is not None:
            usage = data.get('usage') or {}
            if isinstance(usage, dict) and isinstance(usage.get('prompt_tokens'), int) and isinstance(usage.get('completion_tokens'), int):
                ledger.usage(reservation, usage['prompt_tokens'], usage['completion_tokens'])
        self._circuit_success()
        latency = int((time.perf_counter() - started) * 1000)
        return ModelReply(text=text.strip(), model=model, provider=provider, raw=data, latency_ms=latency)

    @staticmethod
    def _endpoint(base_url: str, path: str) -> str:
        base = base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        if base.endswith(("/api/v1", "/v1", "/v1beta/openai", "/openai")):
            return f"{base}/{path}"
        return f"{base}/v1/{path}"

    @staticmethod
    def _extract_json(text: str) -> Any:
        stripped = text.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.I)
            stripped = re.sub(r"\s*```$", "", stripped)
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            start = stripped.find("{")
            end = stripped.rfind("}")
            if start >= 0 and end > start:
                return json.loads(stripped[start : end + 1])
            raise
