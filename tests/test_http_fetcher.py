import requests

from ingest import fetch as fetch_mod


class FakeResp:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}", response=self)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.headers = {}
        self.responses = list(responses)
        self.calls = 0

    def get(self, url, timeout):
        self.calls += 1
        return self.responses.pop(0)


def test_transient_401_is_retried(monkeypatch):
    monkeypatch.setattr(fetch_mod.time, "sleep", lambda s: None)
    session = FakeSession([FakeResp(401), FakeResp(200, {"ok": True})])
    assert fetch_mod.http_fetcher(session, pause=0)("u") == {"ok": True}
    assert session.calls == 2


def test_404_fails_without_retry(monkeypatch):
    monkeypatch.setattr(fetch_mod.time, "sleep", lambda s: None)
    session = FakeSession([FakeResp(404), FakeResp(200, {})])
    try:
        fetch_mod.http_fetcher(session, pause=0)("u")
    except requests.HTTPError:
        pass
    else:
        raise AssertionError("expected HTTPError")
    assert session.calls == 1
