import argparse
import logging
import signal
import threading

import httpx
import uvicorn
from prometheus_client import start_http_server
from sqlalchemy.engine import Engine

from uptime_api.api import create_app
from uptime_api.checks import HttpChecker, TcpChecker
from uptime_api.config import Settings
from uptime_api.db import make_engine, make_session_factory, migrate
from uptime_api.monitor import Monitor

HTTP_PORT = 8000
METRICS_PORT = 9100


def run_worker(engine: Engine, settings: Settings) -> None:
    start_http_server(METRICS_PORT)
    stop = threading.Event()
    for shutdown_signal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(shutdown_signal, lambda *_: stop.set())

    with httpx.Client(timeout=settings.check_timeout_seconds, follow_redirects=True) as client:
        checkers = {"http": HttpChecker(client), "tcp": TcpChecker(settings.check_timeout_seconds)}
        Monitor(make_session_factory(engine), checkers).run_forever(
            settings.check_interval_seconds, stop
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="uptime-api")
    parser.add_argument("command", choices=["serve", "worker", "migrate"])
    command = parser.parse_args(argv).command

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = Settings.from_env()
    engine = make_engine(settings.database_url)

    if command == "migrate":
        migrate(engine)
    elif command == "serve":
        uvicorn.run(create_app(engine), host="0.0.0.0", port=HTTP_PORT)
    else:
        run_worker(engine, settings)
