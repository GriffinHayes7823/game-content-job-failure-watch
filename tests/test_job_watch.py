from src.job_watch import JobKind, JobResult, watch_job


class RecordingReporter:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def capture(self, *, payload: dict, idempotency_key: str) -> dict:
        self.calls.append({"payload": payload, "idempotency_key": idempotency_key})
        return {"event_id": "evt_asset_42"}


def test_failed_player_asset_batch_is_grouped_by_job_and_stage() -> None:
    reporter = RecordingReporter()
    result = JobResult(
        run_id="asset-run-42",
        job_kind=JobKind.PLAYER_ASSET,
        stage="thumbnail-render",
        processed_items=80,
        failed_items=3,
    )

    decision = watch_job(result, reporter)

    assert decision.status == "attention_required"
    assert decision.report_id == "evt_asset_42"
    assert reporter.calls[0]["idempotency_key"] == "scheduled-job:asset-run-42"
    assert reporter.calls[0]["payload"]["fingerprint"] == [
        "player_asset",
        "thumbnail-render",
    ]


def test_healthy_live_event_batch_does_not_report() -> None:
    reporter = RecordingReporter()
    result = JobResult(
        run_id="live-run-9",
        job_kind=JobKind.LIVE_EVENT,
        stage="publish",
        processed_items=12,
    )

    decision = watch_job(result, reporter)

    assert decision.status == "healthy"
    assert reporter.calls == []


def test_old_moderation_item_requires_attention() -> None:
    reporter = RecordingReporter()
    result = JobResult(
        run_id="mod-run-7",
        job_kind=JobKind.MODERATION_QUEUE,
        stage="policy-review",
        processed_items=25,
        oldest_pending_minutes=41,
    )

    decision = watch_job(result, reporter)

    assert decision.reason == "oldest moderation item is 41 minutes old"
    assert len(reporter.calls) == 1
