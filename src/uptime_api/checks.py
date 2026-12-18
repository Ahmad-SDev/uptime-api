import socket
import time
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass(frozen=True)
class CheckOutcome:
    is_up: bool
    latency_ms: float | None
    error: str | None = None


class Checker(Protocol):
    def check(self, address: str) -> CheckOutcome: ...


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


class HttpChecker:
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def check(self, address: str) -> CheckOutcome:
        started = time.perf_counter()
        try:
            response = self._client.get(address)
        except httpx.HTTPError as exc:
            return CheckOutcome(is_up=False, latency_ms=None, error=type(exc).__name__)
        latency_ms = _elapsed_ms(started)
        if response.status_code >= 400:
            return CheckOutcome(False, latency_ms, f"HTTP {response.status_code}")
        return CheckOutcome(True, latency_ms)


class TcpChecker:
    def __init__(self, timeout_seconds: float) -> None:
        self._timeout_seconds = timeout_seconds

    def check(self, address: str) -> CheckOutcome:
        host, _, port = address.rpartition(":")
        started = time.perf_counter()
        try:
            with socket.create_connection((host, int(port)), timeout=self._timeout_seconds):
                pass
        except (OSError, ValueError) as exc:
            return CheckOutcome(is_up=False, latency_ms=None, error=type(exc).__name__)
        return CheckOutcome(True, _elapsed_ms(started))
