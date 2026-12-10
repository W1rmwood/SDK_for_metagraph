from __future__ import annotations

import json as stdlib_json
import time
from collections.abc import Mapping
from types import TracebackType
from typing import Any, Self
from urllib.parse import urlparse

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential


class SDKError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        detail: Any = None,
        cause: BaseException | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.detail = detail
        self.cause = cause


class TimeoutError(SDKError):
    pass


class UnavailableError(SDKError):
    pass


class HTTPError(SDKError):
    pass


class RevisionConflictError(HTTPError):
    pass


class NotFoundError(HTTPError):
    pass


class InvalidResponseError(SDKError):
    pass


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_seconds: float = 30.0):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if recovery_seconds <= 0:
            raise ValueError("recovery_seconds must be greater than 0")
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self.failures = 0
        self.opened_at: float | None = None

    def allow_request(self) -> bool:
        if self.opened_at is None:
            return True
        if time.monotonic() - self.opened_at >= self.recovery_seconds:
            self.opened_at = None
            self.failures = 0
            return True
        return False

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.monotonic()


_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


def is_temporary(error: BaseException) -> bool:
    if isinstance(error, (TimeoutError, UnavailableError)):
        return True
    return isinstance(error, HTTPError) and error.status in _RETRYABLE_STATUS


class HTTPTransport:
    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
        *,
        retries: int = 2,
        circuit_breaker: CircuitBreaker | None = None,
    ):
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must be an absolute http:// or https:// URL")
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be an absolute http:// or https:// URL")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("timeout must be greater than 0")
        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
            raise ValueError("retries must be zero or greater")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self._client = httpx.AsyncClient(timeout=timeout, follow_redirects=False)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        allow_retry: bool = False,
        operation_name: str = "request",
    ) -> Any:
        if not self.circuit_breaker.allow_request():
            raise UnavailableError("Circuit breaker is open")

        attempts = self.retries + 1 if allow_retry else 1

        @retry(
            retry=retry_if_exception(is_temporary),
            stop=stop_after_attempt(attempts),
            wait=wait_exponential(multiplier=0.1, min=0.1, max=1.0),
            reraise=True,
        )
        async def send() -> Any:
            try:
                response = await self._client.request(
                    method,
                    f"{self.base_url}{path}",
                    params={k: v for k, v in (params or {}).items() if v is not None},
                    json=json,
                )
            except httpx.TimeoutException as exc:
                raise TimeoutError(f"Timeout during {operation_name}", cause=exc) from exc
            except httpx.TransportError as exc:
                raise UnavailableError(f"Storage unavailable during {operation_name}", cause=exc) from exc

            if response.status_code == 409:
                try:
                    detail = response.json()
                except stdlib_json.JSONDecodeError:
                    detail = response.text
                raise RevisionConflictError(
                    f"Revision conflict during {operation_name}: {detail}",
                    status=response.status_code,
                    detail=detail,
                )
            if response.is_error:
                try:
                    detail = response.json()
                except stdlib_json.JSONDecodeError:
                    detail = response.text
                if response.status_code == 404:
                    error_type = NotFoundError
                elif response.status_code >= 500:
                    error_type = UnavailableError
                else:
                    error_type = HTTPError
                raise error_type(
                    f"HTTP {response.status_code} during {operation_name}: {detail}",
                    status=response.status_code,
                    detail=detail,
                )

            if response.status_code == 204:
                return None
            try:
                return response.json()
            except Exception as exc:
                raise InvalidResponseError(
                    f"Storage returned invalid JSON during {operation_name}",
                    status=response.status_code,
                    cause=exc,
                ) from exc

        try:
            result = await send()
            self.circuit_breaker.record_success()
            return result
        except TimeoutError:
            self.circuit_breaker.record_failure()
            raise
        except UnavailableError:
            self.circuit_breaker.record_failure()
            raise
        except HTTPError as exc:
            if exc.status in _RETRYABLE_STATUS:
                self.circuit_breaker.record_failure()
            raise
