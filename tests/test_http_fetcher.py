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


def test_long_401_block_is_waited_out(monkeypatch):
    waits = []
    monkeypatch.setattr(fetch_mod.time, "sleep", waits.append)
    # Blocked for 5 requests (longer than the 5xx retry budget), then OK.
    session = FakeSession([FakeResp(401)] * 5 + [FakeResp(200, {"ok": True})])
    assert fetch_mod.http_fetcher(session, pause=0)("u") == {"ok": True}
    assert [w for w in waits if w] == [30, 60, 120, 240, 300]


def test_401_gives_up_after_block_waits(monkeypatch):
    monkeypatch.setattr(fetch_mod.time, "sleep", lambda s: None)
    session = FakeSession([FakeResp(401)] * 3)
    try:
        fetch_mod.http_fetcher(session, pause=0, block_waits=(1, 1))("u")
    except requests.HTTPError:
        pass
    else:
        raise AssertionError("expected HTTPError")
    assert session.calls == 3


def test_5xx_still_uses_short_backoff(monkeypatch):
    waits = []
    monkeypatch.setattr(fetch_mod.time, "sleep", waits.append)
    session = FakeSession([FakeResp(504), FakeResp(504), FakeResp(200, {})])
    assert fetch_mod.http_fetcher(session, pause=0)("u") == {}
    assert [w for w in waits if w] == [1, 2]
