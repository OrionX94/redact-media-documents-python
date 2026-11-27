"""PII redaction boundary for media archive documents."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Mapping, Protocol
from urllib import error, request


class ArchiveError(RuntimeError):
    """An API or workflow error that can be shown to the caller."""

    def __init__(self, code: str, detail: Mapping[str, Any], status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = dict(detail)
        self.status = status


class HttpTransport(Protocol):
    def send(self, method: str, url: str, headers: Mapping[str, str], body: bytes) -> tuple[int, bytes, Mapping[str, str]]:
        pass


class UrlLibTransport:
    def send(self, method: str, url: str, headers: Mapping[str, str], body: bytes) -> tuple[int, bytes, Mapping[str, str]]:
        req = request.Request(url, data=body, headers=dict(headers), method=method)
        try:
            with request.urlopen(req, timeout=30) as response:
                return response.status, response.read(), dict(response.headers)
        except error.HTTPError as exc:
            return exc.code, exc.read(), dict(exc.headers)


class InfraiPdfClient:
    def __init__(self, api_key: str, transport: HttpTransport | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key
        self.transport = transport or UrlLibTransport()
        self.base_url = base_url.rstrip("/")

    def redact(self, pdf: str, patterns: list[str]) -> Mapping[str, Any]:
        body = {"pdf": pdf, "patterns": patterns}
        return self._post("/v1/pdf/redact", body)

    def job(self, job_id: str) -> Mapping[str, Any]:
        return self._get(f"/v1/pdf/job/get/{job_id}")

    def _post(self, path: str, body: Mapping[str, Any]) -> Mapping[str, Any]:
        return self._request("POST", path, body)

    def _get(self, path: str) -> Mapping[str, Any]:
        return self._request("GET", path, None)

    def _request(self, method: str, path: str, body: Mapping[str, Any] | None) -> Mapping[str, Any]:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        encoded = json.dumps(body).encode() if body is not None else b""
        for attempt in range(4):
            status, raw, response_headers = self.transport.send(method, self.base_url + path, headers, encoded)
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                detail = envelope.get("error") or {"message": "request rejected"}
                code = str(detail.get("code", "REQUEST_REJECTED"))
                if status < 500:
                    raise ArchiveError(code, detail, status)
                if status != 429:
                    raise ArchiveError(code, detail, status)
            else:
                return envelope
            retry_after = response_headers.get("Retry-After")
            delay = float(retry_after) if retry_after else 2**attempt
            time.sleep(delay)
        raise ArchiveError("RETRY_EXHAUSTED", {"message": "request retry budget exhausted"}, 429)


@dataclass(frozen=True)
class MediaDocument:
    document_id: str
    pdf: str
    creator_id: str
    pii_patterns: tuple[str, ...]


@dataclass(frozen=True)
class ArchiveDecision:
    document_id: str
    creator_id: str
    state: str
    job_id: str | None


def redact_before_archive(document: MediaDocument, client: InfraiPdfClient) -> ArchiveDecision:
    if not document.pii_patterns:
        raise ValueError("at least one PII pattern is required")
    result = client.redact(document.pdf, list(document.pii_patterns))
    data = result.get("data") or {}
    job_id = data.get("job_id")
    return ArchiveDecision(document.document_id, document.creator_id, "redaction_submitted", job_id)


def main() -> int:
    api_key = os.environ.get("INFRAI_API_KEY")
    if not api_key:
        raise SystemExit("INFRAI_API_KEY is required")
    document = MediaDocument("media-001", "input.pdf", "creator-001", ("email", "phone"))
    decision = redact_before_archive(document, InfraiPdfClient(api_key))
    print(json.dumps(decision.__dict__, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
