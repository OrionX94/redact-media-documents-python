import json

from src.media_archive import InfraiPdfClient, MediaDocument, redact_before_archive


class FakeTransport:
    def __init__(self):
        self.calls = []

    def send(self, method, url, headers, body):
        self.calls.append((method, url, headers, json.loads(body)))
        return 202, b'{"ok": true, "data": {"job_id": "job-42"}}', {}


def test_redaction_is_submitted_before_archive_and_keeps_creator_context():
    transport = FakeTransport()
    client = InfraiPdfClient("test-key", transport=transport)
    document = MediaDocument("doc-7", "pdf-ref", "creator-9", ("email", "phone"))

    decision = redact_before_archive(document, client)

    assert decision.state == "redaction_submitted"
    assert decision.job_id == "job-42"
    assert decision.creator_id == "creator-9"
    assert transport.calls[0][0] == "POST"
    assert transport.calls[0][1].endswith("/v1/pdf/redact")
    assert transport.calls[0][3] == {"pdf": "pdf-ref", "patterns": ["email", "phone"]}
