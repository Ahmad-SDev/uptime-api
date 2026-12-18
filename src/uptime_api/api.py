import time
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from uptime_api.db import is_reachable, make_session_factory
from uptime_api.metrics import API_LATENCY, API_REQUESTS
from uptime_api.models import CheckResult, Target


class TargetIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["http", "tcp"]
    address: str = Field(min_length=1, max_length=255)


class TargetOut(TargetIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    is_up: bool
    latency_ms: float | None
    error: str | None
    checked_at: datetime


class TargetStatus(BaseModel):
    target: TargetOut
    last_result: ResultOut | None


def create_app(engine: Engine) -> FastAPI:
    session_factory = make_session_factory(engine)
    app = FastAPI(title="uptime-api")

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    SessionDep = Annotated[Session, Depends(get_session)]

    @app.middleware("http")
    async def record_request(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        API_REQUESTS.labels(request.method, path, response.status_code).inc()
        API_LATENCY.labels(request.method, path).observe(time.perf_counter() - started)
        return response

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz(response: Response) -> dict[str, str]:
        if not is_reachable(engine):
            response.status_code = 503
            return {"status": "database unreachable"}
        return {"status": "ready"}

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/targets", response_model=list[TargetOut])
    def list_targets(session: SessionDep):
        return session.scalars(select(Target).order_by(Target.id)).all()

    @app.post("/targets", response_model=TargetOut, status_code=201)
    def create_target(payload: TargetIn, session: SessionDep):
        target = Target(**payload.model_dump())
        session.add(target)
        try:
            session.commit()
        except IntegrityError:
            raise HTTPException(409, f"target {payload.name!r} already exists") from None
        return target

    @app.delete("/targets/{target_id}", status_code=204)
    def delete_target(target_id: int, session: SessionDep) -> None:
        target = session.get(Target, target_id)
        if target is None:
            raise HTTPException(404, "target not found")
        session.delete(target)
        session.commit()

    @app.get("/targets/{target_id}/results", response_model=list[ResultOut])
    def target_results(
        target_id: int,
        session: SessionDep,
        limit: Annotated[int, Query(ge=1, le=500)] = 50,
    ):
        if session.get(Target, target_id) is None:
            raise HTTPException(404, "target not found")
        newest_first = (
            select(CheckResult)
            .where(CheckResult.target_id == target_id)
            .order_by(CheckResult.id.desc())
            .limit(limit)
        )
        return session.scalars(newest_first).all()

    @app.get("/status", response_model=list[TargetStatus])
    def status(session: SessionDep):
        latest = (
            select(CheckResult.target_id, func.max(CheckResult.id).label("result_id"))
            .group_by(CheckResult.target_id)
            .subquery()
        )
        rows = session.execute(
            select(Target, CheckResult)
            .outerjoin(latest, latest.c.target_id == Target.id)
            .outerjoin(CheckResult, CheckResult.id == latest.c.result_id)
            .order_by(Target.id)
        ).all()
        return [
            TargetStatus(
                target=TargetOut.model_validate(target),
                last_result=ResultOut.model_validate(result) if result else None,
            )
            for target, result in rows
        ]

    return app
