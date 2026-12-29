"""Fetch HSBC SVNS data from World Rugby's public JSON API into data/raw/.

The pipeline is idempotent:
  * every item has one fixed path, so a re-run overwrites rather than duplicates;
  * files are written to a temp file and renamed, so a crash never leaves half a file;
  * a file is only rewritten when its content changes (compared by sha256);
  * completed matches (status "C") are fetched once and then skipped;
  * fields that change on every request (match clock, player age) are stripped
    before saving, so re-fetching unchanged data gives byte-identical files;
  * data/ingest_log.csv is upserted by (endpoint, id), never appended.
  * new tournaments are found in each series' standings (its `events` list) and
    added to data/seeds/events.csv once they have started; the seed is rewritten
    sorted, and only when a new event appears.

Running it twice in a row leaves `git status` clean the second time.

Usage:
    python -m ingest.fetch                 # all events in data/seeds/events.csv, plus any
                                           # newly started ones found in the standings
    python -m ingest.fetch --event <id>    # one event only
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import requests

API_BASE = "https://api.wr-rims-prod.pulselive.com/rugby/v3"
ROOT = Path(__file__).resolve().parent.parent
SEEDS_DIR = ROOT / "data" / "seeds"
RAW_DIR = ROOT / "data" / "raw"
LOG_PATH = ROOT / "data" / "ingest_log.csv"

MATCH_ENDPOINTS = ("stats", "timeline", "summary")
COMPLETED = "C"
# Keys whose values change on every request even when nothing happened.
VOLATILE_KEYS = frozenset({"clock", "age"})

log = logging.getLogger("ingest")

FetchJson = Callable[[str], Any]


# --------------------------------------------------------------------------- helpers

def slug(value: str) -> str:
    return value.strip().lower().replace(" ", "")


def strip_volatile(obj: Any) -> Any:
    """Recursively drop keys that change between identical requests."""
    if isinstance(obj, dict):
        return {k: strip_volatile(v) for k, v in obj.items() if k not in VOLATILE_KEYS}
    if isinstance(obj, list):
        return [strip_volatile(v) for v in obj]
    return obj


def canonical_bytes(obj: Any) -> bytes:
    """Stable serialisation: same data in, same bytes out."""
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# The API sometimes answers 401/403/429 on public endpoints that need no auth.
# These blocks can last a minute or more (2026-12-16 cleared within minutes;
# 2026-12-29 outlasted 15s of retries, then a rerun ~5 min later passed), so
# they get their own, much longer waits than 5xx errors.
RETRYABLE_4XX = {401, 403, 429}
BLOCK_WAITS = (30, 60, 120, 240, 300)  # seconds; ~12.5 minutes in total


class _Blocked(requests.HTTPError):
    """A 401/403/429 that is worth waiting out."""


def http_fetcher(session: requests.Session | None = None, pause: float = 0.5,
                 retries: int = 5, block_waits: tuple[int, ...] = BLOCK_WAITS) -> FetchJson:
    """Polite JSON fetcher: one request at a time, retries with backoff on errors.

    5xx and network errors retry up to `retries` times with 1, 2, 4... second
    waits. 401/403/429 retry once per entry in `block_waits`.
    """
    session = session or requests.Session()
    session.headers.update({"User-Agent": "svns-portfolio-pipeline/1.0", "Accept": "application/json"})

    def fetch(url: str) -> Any:
        attempt = blocked = 0
        while True:
            try:
                resp = session.get(url, timeout=60)
                if resp.status_code in RETRYABLE_4XX:
                    raise _Blocked(f"{resp.status_code} from {url}")
                if resp.status_code >= 500:
                    raise requests.HTTPError(f"{resp.status_code} from {url}")
                resp.raise_for_status()
                return resp.json()
            except _Blocked as exc:
                if blocked >= len(block_waits):
                    raise
                wait = block_waits[blocked]
                blocked += 1
                log.warning("API refused %s; waiting %ss before retry %s/%s (%s)",
                            url, wait, blocked, len(block_waits), exc)
                time.sleep(wait)
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
                attempt += 1
                if attempt >= retries or (
                    isinstance(exc, requests.HTTPError) and exc.response is not None
                    and exc.response.status_code < 500
                ):
                    raise
                wait = 2 ** (attempt - 1)
                log.warning("retrying %s in %ss (%s)", url, wait, exc)
                time.sleep(wait)
            finally:
                time.sleep(pause)

    return fetch


# --------------------------------------------------------------------------- seeds

@dataclass(frozen=True)
class Event:
    event_id: str
    season: str
    competition: str
    gender: str
    city: str

    @property
    def folder(self) -> Path:
        return Path(self.season) / slug(self.competition) / self.gender / self.event_id


@dataclass(frozen=True)
class Series:
    series_id: str
    season: str
    competition: str
    gender: str

    @property
    def folder(self) -> Path:
        return Path(self.season) / slug(self.competition) / self.gender


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_events(path: Path = SEEDS_DIR / "events.csv") -> list[Event]:
    return [Event(r["event_id"], r["season"], r["competition"], r["gender"], r["city"])
            for r in read_csv(path)]


EVENT_FIELDS = ("event_id", "season", "competition", "gender", "city", "start_date", "end_date")


def discover_events(standings: Any, series: Series, now_ms: int) -> list[dict[str, str]]:
    """Seed rows for every tournament in a series' standings that has started.

    The standings payload lists each leg of the season (`events`), including
    future ones. A leg is only taken once its start time has passed, so the
    dashboard never shows a tournament with no matches yet.
    """
    rows = []
    for ev in standings.get("events") or []:
        start, end = ev.get("start") or {}, ev.get("end") or {}
        if not ev.get("id") or start.get("millis") is None or start["millis"] > now_ms:
            continue
        rows.append({
            "event_id": str(ev["id"]), "season": series.season, "competition": series.competition,
            "gender": series.gender, "city": ev.get("abbr") or ev.get("label") or "",
            "start_date": start.get("label") or "", "end_date": end.get("label") or "",
        })
    return rows


def add_events_to_seed(path: Path, rows: list[dict[str, str]]) -> list[Event]:
    """Add rows whose event_id isn't in the seed yet. Returns the events added.

    Existing rows are never changed (a hand edit stays put). The file is rewritten
    sorted by series and start date, and only when something new was added.
    """
    existing = read_csv(path) if path.exists() else []
    known = {r["event_id"] for r in existing}
    new = []
    for r in rows:
        if r["event_id"] not in known:
            known.add(r["event_id"])
            new.append(r)
    if not new:
        return []
    merged = sorted(existing + new, key=lambda r: (r["season"], r["competition"], r["start_date"],
                                                   r["gender"], r["event_id"]))
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=EVENT_FIELDS, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(merged)
    atomic_write(path, buf.getvalue().encode("utf-8"))
    return [Event(r["event_id"], r["season"], r["competition"], r["gender"], r["city"]) for r in new]


def load_series(path: Path = SEEDS_DIR / "series.csv") -> list[Series]:
    return [Series(r["series_id"], r["season"], r["competition"], r["gender"])
            for r in read_csv(path)]


# --------------------------------------------------------------------------- ingest

class IngestLog:
    """CSV keyed by (endpoint, id). Rows change only when the content changes."""

    FIELDS = ("endpoint", "id", "path", "sha256", "changed_at")

    def __init__(self, path: Path):
        self.path = path
        self.rows: dict[tuple[str, str], dict[str, str]] = {}
        if path.exists():
            for row in read_csv(path):
                self.rows[(row["endpoint"], row["id"])] = row

    def upsert(self, endpoint: str, item_id: str, path: str, digest: str, now: str) -> None:
        key = (endpoint, item_id)
        old = self.rows.get(key)
        if old and old["sha256"] == digest and old["path"] == path:
            return
        self.rows[key] = {"endpoint": endpoint, "id": item_id, "path": path,
                          "sha256": digest, "changed_at": now}

    def save(self) -> None:
        lines = [",".join(self.FIELDS)]
        for key in sorted(self.rows):
            lines.append(",".join(self.rows[key][f] for f in self.FIELDS))
        data = ("\n".join(lines) + "\n").encode("utf-8")
        if self.path.exists() and self.path.read_bytes() == data:
            return
        atomic_write(self.path, data)


@dataclass
class RunStats:
    fetched: int = 0
    written: int = 0
    unchanged: int = 0
    skipped: int = 0
    failed: list[str] = field(default_factory=list)


class Ingestor:
    def __init__(self, fetch_json: FetchJson, raw_dir: Path = RAW_DIR, log_path: Path = LOG_PATH,
                 now: Callable[[], str] | None = None, events_seed: Path | None = None,
                 now_ms: Callable[[], int] | None = None):
        self.fetch_json = fetch_json
        # Where discovered events are recorded. None turns discovery off.
        self.events_seed = events_seed
        self.now_ms = now_ms or (lambda: int(time.time() * 1000))
        self.raw_dir = raw_dir
        self.log = IngestLog(log_path)
        self.now = now or (lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.stats = RunStats()

    def _save(self, endpoint: str, item_id: str, rel_path: Path, payload: Any) -> None:
        data = canonical_bytes(strip_volatile(payload))
        digest = sha256(data)
        path = self.raw_dir / rel_path
        if path.exists() and sha256(path.read_bytes()) == digest:
            self.stats.unchanged += 1
        else:
            atomic_write(path, data)
            self.stats.written += 1
        self.log.upsert(endpoint, item_id, rel_path.as_posix(), digest, self.now())

    def _get(self, url: str) -> Any:
        self.stats.fetched += 1
        return self.fetch_json(url)

    def ingest_standings(self, series: Series) -> Any:
        payload = self._get(f"{API_BASE}/series/{series.series_id}/standings")
        self._save("standings", series.series_id, series.folder / "standings.json", payload)
        return payload

    def ingest_event(self, event: Event) -> None:
        schedule = self._get(f"{API_BASE}/event/{event.event_id}/schedule")
        self._save("schedule", event.event_id, event.folder / "schedule.json", schedule)

        for match in schedule.get("matches", []):
            match_id = match["matchId"]
            completed = match.get("status") == COMPLETED
            paths = {ep: event.folder / "matches" / f"{match_id}.{ep}.json" for ep in MATCH_ENDPOINTS}
            if not completed:
                # Not finished yet: the schedule already holds it; details come once it's done.
                continue
            if all((self.raw_dir / p).exists() for p in paths.values()):
                self.stats.skipped += 1
                continue
            for ep, rel in paths.items():
                url = f"{API_BASE}/match/{match_id}/{ep}"
                try:
                    payload = self._get(url)
                except requests.RequestException as exc:
                    # One bad match must not sink the run. Its files stay incomplete,
                    # so the next run retries it.
                    log.warning("giving up on %s for now: %s", url, exc)
                    self.stats.failed.append(url)
                    continue
                self._save(f"match_{ep}", match_id, rel, payload)

    def run(self, events: list[Event], series: list[Series]) -> RunStats:
        discovered: list[dict[str, str]] = []
        for s in series:
            log.info("standings: %s %s %s", s.season, s.competition, s.gender)
            standings = self.ingest_standings(s)
            discovered += discover_events(standings, s, self.now_ms())
        if self.events_seed is not None and discovered:
            known = {e.event_id for e in events}
            for e in add_events_to_seed(self.events_seed, discovered):
                if e.event_id not in known:
                    log.info("new event found in standings: %s %s %s %s",
                             e.season, e.competition, e.gender, e.city)
                    events = [*events, e]
        for e in events:
            log.info("event: %s %s %s %s", e.season, e.competition, e.gender, e.city)
            self.ingest_event(e)
        self.log.save()
        return self.stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--event", help="only ingest this event_id")
    parser.add_argument("--pause", type=float, default=0.5, help="seconds between requests")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    events = load_events()
    series = load_series()
    if args.event:
        events = [e for e in events if e.event_id == args.event]
        series = []
    seed = None if args.event else SEEDS_DIR / "events.csv"
    stats = Ingestor(http_fetcher(pause=args.pause), events_seed=seed).run(events, series)
    log.info("done: fetched=%d written=%d unchanged=%d skipped=%d failed=%d",
             stats.fetched, stats.written, stats.unchanged, stats.skipped, len(stats.failed))
    if stats.failed:
        # GitHub Actions annotation; the run still commits what it got.
        print(f"::warning::{len(stats.failed)} request(s) failed and will be retried next run")
        if stats.fetched == len(stats.failed):
            return 1  # nothing worked at all: the API is probably down
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
