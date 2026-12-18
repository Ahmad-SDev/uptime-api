import logging
import threading
from collections.abc import Callable, Mapping

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from uptime_api.checks import Checker
from uptime_api.metrics import record_check
from uptime_api.models import CheckResult, Target

log = logging.getLogger(__name__)


class Monitor:
    def __init__(
        self, session_factory: Callable[[], Session], checkers: Mapping[str, Checker]
    ) -> None:
        self._session_factory = session_factory
        self._checkers = checkers

    def run_once(self) -> int:
        with self._session_factory() as session:
            targets = session.scalars(select(Target)).all()
            for target in targets:
                outcome = self._checkers[target.kind].check(target.address)
                session.add(
                    CheckResult(
                        target_id=target.id,
                        is_up=outcome.is_up,
                        latency_ms=outcome.latency_ms,
                        error=outcome.error,
                    )
                )
                record_check(target.name, target.kind, outcome)
            session.commit()
        return len(targets)

    def run_forever(self, interval_seconds: float, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                log.info("checked %d targets", self.run_once())
            except SQLAlchemyError:
                log.exception("check round failed, retrying next interval")
            stop.wait(interval_seconds)
