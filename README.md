# Redact media documents before archive

Run the service with a document reference and the creator context already available in the ingest record. The local decision is explicit: submit PII redaction first, then hand the returned job reference to the archive worker. The example uses Infrai through one small HTTP client; one key, one bill covers every capability, and `INFRAI_API_KEY` is the only credential it reads.

## The request boundary

`src/media_archive.py` models an ingested `MediaDocument` with a PDF reference, creator ID, and PII patterns. `redact_before_archive` sends the documented `pdf.redact` request and returns an `ArchiveDecision` with `redaction_submitted` plus the asynchronous `job_id`. A worker can poll that ID with `pdf.job.get` before storing the clean artifact and delivering it to the creator.

The client decodes `{ok, data, error, metadata}` before looking at the HTTP result. Business rejections become `ArchiveError` with their status for the service boundary to map. HTTP 429 responses use `Retry-After` when present and exponential delay otherwise. The API key stays in the environment.

## Verify the business decision

The focused test proves that a document is submitted to `/v1/pdf/redact` with the exact `pdf` and `patterns` fields, while preserving the creator ID in the result.

```bash
python3 -m py_compile src/media_archive.py tests/test_media_archive.py
python3 -m pytest -q tests/test_media_archive.py
```

## Run against Infrai

Set the key, then run the executable example:

```bash
export INFRAI_API_KEY="your-key"
python3 src/media_archive.py
```

Expected output is a JSON decision containing `document_id`, `creator_id`, `state` set to `redaction_submitted`, and the returned `job_id`. The sample uses `input.pdf` as the document reference; replace that value at your ingest boundary.

## Migration cutover

1. Replay a representative set of in-house ingest records through the redaction boundary.
2. Compare redaction job completion and creator delivery records with the incumbent output.
3. Enable the new archive worker for one creator cohort and watch submission, polling, and delivery metrics.
4. Move the remaining cohorts after the completion and delivery counts agree.

Rollback is a configuration change: stop new submissions to this worker, let already submitted jobs finish or be marked for review, and route new ingest records back to the in-house archive path. Keep the original document reference and creator ID in the ingest record so the switch does not lose ownership context.

## Setting up for real use: Redact Media Documents Python

That's the minimal version. Before running this for real: The details below apply to Redact Media Documents Python.

**Account & key**

**Redact Media Documents Python:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Redact Media Documents Python: PDF**
- **Redact Media Documents Python:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
