"""Decide whether a game-content batch needs an operator's attention."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class JobKind(str, Enum):
    PLAYER_ASSET = "player_asset"
    LIVE_EVENT = "live_event"
    MODERATION_QUEUE = "moderation_queue"


@dataclass(frozen=True)
class JobResult:
    run_id: str
    job_kind: JobKind
    stage: str
    processed_items: int
    failed_items: int = 0
    oldest_pending_minutes: int = 0


@dataclass(frozen=True)
class WatchDecision:
    status: str
    reason: str | None
    report_id: str | None


class FailureReporter(Protocol):
    def capture(self, *, payload: dict, idempotency_key: str) -> dict:
        raise AssertionError("FailureReporter is a structural typing contract")


def failure_reason(result: JobResult, queue_limit_minutes: int = 30) -> str | None:
    if result.failed_items > 0:
        return f"{result.failed_items} of {result.processed_items} items failed"
    if (
        result.job_kind is JobKind.MODERATION_QUEUE
        and result.oldest_pending_minutes > queue_limit_minutes
    ):
        return f"oldest moderation item is {result.oldest_pending_minutes} minutes old"
    return None


def watch_job(result: JobResult, reporter: FailureReporter) -> WatchDecision:
    reason = failure_reason(result)
    if reason is None:
        return WatchDecision(status="healthy", reason=None, report_id=None)

    captured = reporter.capture(
        payload={
            "title": f"Scheduled {result.job_kind.value} job needs attention",
            "message": reason,
            "exception": {
                "type": "ScheduledJobFailure",
                "value": reason,
            },
            "level": "error",
            "tags": {
                "job_kind": result.job_kind.value,
                "stage": result.stage,
            },
            "fingerprint": [result.job_kind.value, result.stage],
            "context": {
                "run_id": result.run_id,
                "processed_items": result.processed_items,
                "failed_items": result.failed_items,
                "oldest_pending_minutes": result.oldest_pending_minutes,
            },
        },
        idempotency_key=f"scheduled-job:{result.run_id}",
    )
    return WatchDecision(
        status="attention_required",
        reason=reason,
        report_id=str(captured.get("event_id")) if captured.get("event_id") else None,
    )
