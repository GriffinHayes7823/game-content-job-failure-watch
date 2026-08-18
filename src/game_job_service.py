"""HTTP route called by game backend jobs after each scheduled run."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .infrai import InfraiError, build_infrai
from .job_watch import JobKind, JobResult, WatchDecision, watch_job


class JobRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    job_kind: JobKind
    stage: str = Field(min_length=1)
    processed_items: int = Field(ge=0)
    failed_items: int = Field(default=0, ge=0)
    oldest_pending_minutes: int = Field(default=0, ge=0)


class JobRunResponse(BaseModel):
    status: str
    reason: str | None
    report_id: str | None


app = FastAPI(title="Game Job Failure Watch")


@app.post("/job-runs", response_model=JobRunResponse)
def record_job_run(request: JobRunRequest) -> JobRunResponse:
    try:
        decision: WatchDecision = watch_job(
            JobResult(**request.model_dump()),
            build_infrai().errors,
        )
    except InfraiError as exc:
        client_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=client_status, detail=exc.detail) from exc
    return JobRunResponse(**decision.__dict__)
