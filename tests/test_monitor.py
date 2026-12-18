from prometheus_client import REGISTRY
from sqlalchemy import select
from sqlalchemy.orm import Session

from uptime_api.checks import CheckOutcome
from uptime_api.db import make_session_factory, migrate
from uptime_api.models import CheckResult, Target
from uptime_api.monitor import Monitor


class FixedChecker:
    def __init__(self, outcome: CheckOutcome) -> None:
        self.outcome = outcome
        self.checked: list[str] = []

    def check(self, address: str) -> CheckOutcome:
        self.checked.append(address)
        return self.outcome


def test_run_once_checks_every_target_and_stores_results(clean_engine):
    with Session(clean_engine) as session:
        session.add_all(
            [
                Target(name="shop", kind="http", address="https://shop.test/"),
                Target(name="mail", kind="tcp", address="mail.test:25"),
            ]
        )
        session.commit()
    http = FixedChecker(CheckOutcome(is_up=True, latency_ms=12.0))
    tcp = FixedChecker(CheckOutcome(is_up=False, latency_ms=None, error="TimeoutError"))
    monitor = Monitor(make_session_factory(clean_engine), {"http": http, "tcp": tcp})

    assert monitor.run_once() == 2

    assert http.checked == ["https://shop.test/"]
    assert tcp.checked == ["mail.test:25"]
    with Session(clean_engine) as session:
        errors = {r.error for r in session.scalars(select(CheckResult))}
    assert errors == {None, "TimeoutError"}
    assert REGISTRY.get_sample_value("uptime_target_up", {"target": "shop"}) == 1
    assert REGISTRY.get_sample_value("uptime_target_up", {"target": "mail"}) == 0


def test_migrate_can_run_twice(clean_engine):
    migrate(clean_engine)
    migrate(clean_engine)
