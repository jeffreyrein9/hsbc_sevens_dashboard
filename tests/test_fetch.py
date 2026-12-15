"""Idempotency tests for ingest/fetch.py, using a fake API (no network)."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import pytest

from ingest.fetch import API_BASE, Event, Ingestor, Series, strip_volatile

EVENT = Event("ev1", "2027", "SVNS", "men", "Dubai")
SERIES = Series("ser1", "2027", "SVNS", "men")


def _match(mid: str, status: str) -> dict:
    return {"matchId": mid, "status": status, "clock": {"secs": 123}, "scores": [22, 10]}


class FakeApi:
    def __init__(self):
        self.calls: list[str] = []
        self.clock = 0
        self.responses = {
            f"{API_BASE}/series/ser1/standings": {"entries": [{"team": "FIJ", "totalPoints": "20"}]},
            f"{API_BASE}/event/ev1/schedule": {
                "event": {"id": "ev1"},
                "matches": [_match("m1", "C"), _match("m2", "U")],
            },
        }
        for ep in ("stats", "timeline", "summary"):
            self.responses[f"{API_BASE}/match/m1/{ep}"] = {
                "match": {"matchId": "m1", "clock": {"secs": 1}},
                "players": [{"name": "A", "age": {"days": 1}, "Tries": 2}],
            }

    def __call__(self, url: str):
        self.calls.append(url)
        self.clock += 1
        data = copy.deepcopy(self.responses[url])
        # Simulate the real API: volatile fields differ on every request.
        if "matches" in data:
            for m in data["matches"]:
                m["clock"]["secs"] = self.clock
        if "match" in data:
            data["match"]["clock"]["secs"] = self.clock
        for p in data.get("players", []):
            p["age"]["days"] = self.clock
        return data


def snapshot(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def setup(tmp_path):
    api = FakeApi()
    raw = tmp_path / "raw"
    log = tmp_path / "ingest_log.csv"

    def run():
        return Ingestor(api, raw_dir=raw, log_path=log, now=lambda: f"t{len(api.calls)}").run([EVENT], [SERIES])

    return api, tmp_path, run


def test_second_run_changes_nothing(setup):
    api, root, run = setup
    first = run()
    before = snapshot(root)
    second = run()
    assert snapshot(root) == before
    assert first.written == 5  # standings, schedule, 3 match files
    assert second.written == 0


def test_completed_match_fetched_once(setup):
    api, _, run = setup
    run()
    run()
    assert sum("/match/m1/" in u for u in api.calls) == 3
    # schedule and standings are re-checked every run
    assert sum(u.endswith("/schedule") for u in api.calls) == 2


def test_unfinished_match_not_fetched(setup):
    api, _, run = setup
    run()
    assert not any("/match/m2/" in u for u in api.calls)


def test_changed_data_is_rewritten(setup):
    api, root, run = setup
    run()
    api.responses[f"{API_BASE}/series/ser1/standings"]["entries"][0]["totalPoints"] = "40"
    stats = run()
    assert stats.written == 1
    text = (root / "raw/2027/svns/men/standings.json").read_text()
    assert '"40"' in text


def test_fixed_paths_and_no_temp_files(setup):
    _, root, run = setup
    run()
    files = set(snapshot(root))
    assert "raw/2027/svns/men/ev1/schedule.json" in files
    assert "raw/2027/svns/men/ev1/matches/m1.stats.json" in files
    assert not any(f.endswith(".tmp") for f in files)


def test_strip_volatile_is_recursive():
    data = {"clock": 1, "a": [{"age": 2, "b": 3}], "c": {"clock": 4, "d": 5}}
    assert strip_volatile(data) == {"a": [{"b": 3}], "c": {"d": 5}}


def test_failed_match_is_skipped_then_retried(setup):
    import requests

    api, root, run = setup
    real_call = FakeApi.__call__
    broken = {"on": True}

    def flaky(self, url):
        if broken["on"] and url.endswith("/m1/summary"):
            self.calls.append(url)
            raise requests.HTTPError("504")
        return real_call(self, url)

    FakeApi.__call__ = flaky
    try:
        first = run()
        assert first.failed == [f"{API_BASE}/match/m1/summary"]
        assert (root / "raw/2027/svns/men/ev1/matches/m1.stats.json").exists()
        assert not (root / "raw/2027/svns/men/ev1/matches/m1.summary.json").exists()

        broken["on"] = False
        second = run()
        assert second.failed == []
        assert (root / "raw/2027/svns/men/ev1/matches/m1.summary.json").exists()
        assert second.written == 1  # only the missing file; stats/timeline unchanged
    finally:
        FakeApi.__call__ = real_call
