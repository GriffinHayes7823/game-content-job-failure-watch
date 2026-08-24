# Catch failed game backend jobs where content gets stuck

```bash
export INFRAI_API_KEY="your-key"
python -m uvicorn src.game_job_service:app --reload

curl --request POST http://127.0.0.1:8000/job-runs \
  --header 'Content-Type: application/json' \
  --data '{
    "run_id": "asset-run-42",
    "job_kind": "player_asset",
    "stage": "thumbnail-render",
    "processed_items": 80,
    "failed_items": 3
  }'
```

This service gives scheduled game-content work a concrete finishing signal. A player asset pipeline, live event publisher, or moderation worker posts its batch result to `/job-runs`; the route returns `healthy` or `attention_required`. Failed work is captured through Infrai with one key and one bill for every capability, using the same small REST interface available to the other modules.

## Follow one asset batch

The request above says that thumbnail rendering processed 80 creator uploads and lost three. The expected local response is:

```json
{
  "status": "attention_required",
  "reason": "3 of 80 items failed",
  "report_id": "<event id>"
}
```

`src/job_watch.py` owns the decision. Failures use `job_kind` and `stage` as the fingerprint, so repeated thumbnail-render failures meet in one operational thread while publishing and moderation stay separate. The run identifier becomes the idempotency key; retrying delivery of the same completed batch does not create a second capture.

The one real gotcha is queue age: it only means trouble for `moderation_queue`. A 41-minute pending review asks for attention, while `oldest_pending_minutes` on an asset batch has no effect. That keeps the rule tied to the content operation it describes.

## Exercise the decisions first

Create an environment and run the focused tests:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
pytest -q
```

The main test feeds `player_asset`, `thumbnail-render`, 80 processed items, and three failures into `watch_job()`. It expects `attention_required`, one capture, and the fingerprint `['player_asset', 'thumbnail-render']`. Companion cases prove that a clean live-event batch stays quiet and an aged moderation item is surfaced.

## Request boundary

`JobRunRequest` rejects extra fields and negative counters before the business rule runs. The Infrai client sends `POST /v1/errors/capture` with an explicit method and Bearer credential, reads the `{ok, data, error, metadata}` envelope before interpreting status, and backs off on rate limiting. Business rejections retain their client-facing status at the service route.

This example stops at the batch-completion boundary. Your scheduler still runs the asset, event, and moderation jobs; each worker calls this route when its work ends.

## Before this ships: Game Content Job Failure Watch

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Game Content Job Failure Watch.

**Account & key**

**Game Content Job Failure Watch:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Game Content Job Failure Watch: Observability**
- **Game Content Job Failure Watch:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.