import socket

import httpx

from uptime_api.checks import HttpChecker, TcpChecker


def http_checker_returning(status_code: int) -> HttpChecker:
    transport = httpx.MockTransport(lambda request: httpx.Response(status_code))
    return HttpChecker(httpx.Client(transport=transport))


def test_http_check_is_up_on_success():
    outcome = http_checker_returning(200).check("https://example.test/")

    assert outcome.is_up
    assert outcome.latency_ms is not None
    assert outcome.error is None


def test_http_check_is_down_on_server_error():
    outcome = http_checker_returning(503).check("https://example.test/")

    assert not outcome.is_up
    assert outcome.error == "HTTP 503"


def test_http_check_is_down_when_connection_fails():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    checker = HttpChecker(httpx.Client(transport=httpx.MockTransport(refuse)))

    outcome = checker.check("https://example.test/")

    assert not outcome.is_up
    assert outcome.error == "ConnectError"


def test_tcp_check_is_up_when_port_accepts():
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]

        outcome = TcpChecker(timeout_seconds=2).check(f"127.0.0.1:{port}")

    assert outcome.is_up


def test_tcp_check_is_down_when_port_is_closed():
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]

    outcome = TcpChecker(timeout_seconds=2).check(f"127.0.0.1:{port}")

    assert not outcome.is_up


def test_tcp_check_is_down_for_address_without_port():
    outcome = TcpChecker(timeout_seconds=2).check("example.test")

    assert not outcome.is_up
    assert outcome.error == "ValueError"
