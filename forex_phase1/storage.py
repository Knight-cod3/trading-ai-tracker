"""Tamper-EVIDENT append-only SQLite store (not tamper-proof).

Protections, in order of strength:
  1. BEFORE UPDATE / DELETE triggers abort; a BEFORE INSERT trigger aborts when the key already exists, which also
     blocks INSERT OR REPLACE (REPLACE does not fire DELETE triggers unless recursive_triggers is on; we turn that
     on per connection too).
  2. Saving an identical record again is a no-op ("unchanged"); a different record under an existing key raises
     ConflictError (create a new version instead). The check and insert run in one IMMEDIATE transaction.
  3. Every row stores a SHA-256 of its canonical content and a per-table hash CHAIN
     chain = sha256(previous_chain | content_sha | created_at). verify_integrity() recomputes all hashes, compares
     every typed column with the hashed content, and compares each trigger's SQL with the expected text.
  4. head_hash(table) returns the latest chain value; record it somewhere outside this file (e.g. in your notes or
     git) to also detect deletion of the most recent rows.
Limits: anyone with write access to the .db file can drop or rebuild tables. verify_integrity() is how that is
detected, not prevented. SQLite is for local development.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone

from .core import CostModel, Instrument, MarketSnapshot, require_utc
from .sessions import DEFAULT_WINDOWS, known_labels

SCHEMA_VERSION = 3
TABLES = ("instruments", "cost_models", "market_snapshots")
KEYS = {"instruments": ("symbol", "version"), "cost_models": ("model_id", "version"), "market_snapshots": ("snapshot_id",)}

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS instruments(
 symbol TEXT NOT NULL, version INTEGER NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL,
 created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL, PRIMARY KEY(symbol,version));
CREATE TABLE IF NOT EXISTS cost_models(
 model_id TEXT NOT NULL, version INTEGER NOT NULL, instrument TEXT NOT NULL, effective_from_utc TEXT NOT NULL,
 content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL,
 PRIMARY KEY(model_id,version));
CREATE TABLE IF NOT EXISTS market_snapshots(
 snapshot_id TEXT PRIMARY KEY, observed_at_utc TEXT NOT NULL, received_at_utc TEXT NOT NULL,
 instrument TEXT NOT NULL, session TEXT NOT NULL, timeframe TEXT NOT NULL, bid REAL NOT NULL, ask REAL NOT NULL,
 source TEXT NOT NULL, schema_version INTEGER NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL,
 created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_snap_pair_time ON market_snapshots(instrument,observed_at_utc);
"""


def _trigger_sql(table: str) -> dict[str, str]:
    out = {f"{table}_no_update": f"CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table} BEGIN SELECT RAISE(ABORT,'{table} is append-only'); END",
           f"{table}_no_delete": f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table} BEGIN SELECT RAISE(ABORT,'{table} is append-only'); END"}
    if table in KEYS:
        cond = " AND ".join(f"{k}=NEW.{k}" for k in KEYS[table])
        out[f"{table}_no_replace"] = (f"CREATE TRIGGER {table}_no_replace BEFORE INSERT ON {table} WHEN EXISTS("
                                      f"SELECT 1 FROM {table} WHERE {cond}) BEGIN SELECT RAISE(ABORT,'{table} is append-only: key exists'); END")
    return out


def _norm(sql: str) -> str:
    return " ".join(sql.split()).rstrip(";")


class ConflictError(ValueError):
    """A different record already exists under this key."""


def utc_iso(dt: datetime) -> str:
    """Fixed-width UTC string so lexicographic order == chronological order. Naive datetimes are rejected."""
    require_utc(dt, "datetime")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str)


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _chain(prev: str, content_sha: str, created: str) -> str:
    return _sha(f"{prev}|{content_sha}|{created}")


class Phase1Store:
    def __init__(self, path="forex_phase1.db", clock=None, valid_sessions=None):
        self.path = str(path)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.valid_sessions = frozenset(valid_sessions) if valid_sessions is not None else known_labels(DEFAULT_WINDOWS)
        with closing(self.connect()) as db:
            db.executescript(SCHEMA)
            for t in TABLES + ("schema_meta",):
                for name, sql in _trigger_sql(t).items():
                    db.execute(sql.replace("CREATE TRIGGER", "CREATE TRIGGER IF NOT EXISTS", 1))
            if not db.execute("SELECT 1 FROM schema_meta WHERE key='schema_version'").fetchone():
                db.execute("INSERT INTO schema_meta VALUES('schema_version',?)", (str(SCHEMA_VERSION),))
            got = db.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()[0]
            if got != str(SCHEMA_VERSION):
                raise ValueError(f"database schema_version {got} != code schema_version {SCHEMA_VERSION}")
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.path, isolation_level=None)   # explicit transaction control
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        return db

    def _append(self, table, key_vals, row: dict, content: dict) -> str:
        cj = _canon(content)
        sha = _sha(cj)
        created = utc_iso(self.clock())
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                where = " AND ".join(f"{c}=?" for c in KEYS[table])
                ex = db.execute(f"SELECT content_sha256 FROM {table} WHERE {where}", key_vals).fetchone()
                if ex:
                    db.execute("ROLLBACK")
                    if ex["content_sha256"] == sha:
                        return "unchanged"
                    raise ConflictError(f"{table} {dict(zip(KEYS[table], key_vals))} already exists with different content; "
                                        "records are append-only, so create a new version")
                prev = db.execute(f"SELECT chain_sha256 FROM {table} ORDER BY rowid DESC LIMIT 1").fetchone()
                full = {**row, "content_json": cj, "content_sha256": sha, "created_at_utc": created,
                        "chain_sha256": _chain(prev["chain_sha256"] if prev else "GENESIS", sha, created)}
                db.execute(f"INSERT INTO {table}({','.join(full)}) VALUES({','.join('?' * len(full))})", list(full.values()))
                db.execute("COMMIT")
                return "inserted"
            except ConflictError:
                raise
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def save_instrument(self, x: Instrument) -> str:
        return self._append("instruments", (x.symbol, x.version), {"symbol": x.symbol, "version": x.version}, asdict(x))

    def save_cost_model(self, x: CostModel) -> str:
        with closing(self.connect()) as db:
            if not db.execute("SELECT 1 FROM instruments WHERE symbol=?", (x.instrument,)).fetchone():
                raise ValueError(f"Unknown instrument {x.instrument}; save the instrument first")
        c = asdict(x)
        c["effective_from"] = utc_iso(x.effective_from)
        return self._append("cost_models", (x.model_id, x.version),
                            {"model_id": x.model_id, "version": x.version, "instrument": x.instrument,
                             "effective_from_utc": utc_iso(x.effective_from)}, c)

    def save_snapshot(self, x: MarketSnapshot) -> str:
        if x.session not in self.valid_sessions:
            raise ValueError(f"Unknown session label {x.session!r}; valid: {sorted(self.valid_sessions)}")
        return self._append("market_snapshots", (x.snapshot_id,),
                            {"snapshot_id": x.snapshot_id, "observed_at_utc": utc_iso(x.observed_at),
                             "received_at_utc": utc_iso(x.received_at), "instrument": x.instrument,
                             "session": x.session, "timeframe": x.timeframe, "bid": x.bid, "ask": x.ask,
                             "source": x.source, "schema_version": x.schema_version}, x.to_dict())

    # -- reads
    def count_snapshots(self, instrument=None):
        with closing(self.connect()) as db:
            if instrument is None:
                return db.execute("SELECT COUNT(*) n FROM market_snapshots").fetchone()["n"]
            return db.execute("SELECT COUNT(*) n FROM market_snapshots WHERE instrument=?", (instrument.upper(),)).fetchone()["n"]

    def snapshots_between(self, instrument, start_utc, end_utc):
        """Snapshots with start <= observed_at < end (UTC-aware datetimes required), in time order."""
        a, b = utc_iso(start_utc), utc_iso(end_utc)
        with closing(self.connect()) as db:
            rows = db.execute("SELECT content_json FROM market_snapshots WHERE instrument=? AND observed_at_utc>=? "
                              "AND observed_at_utc<? ORDER BY observed_at_utc", (instrument.upper(), a, b)).fetchall()
        return [json.loads(r["content_json"]) for r in rows]

    def latest_cost_model(self, instrument, as_of_utc, model_id=None, broker=None):
        """Cost model in force at as_of: latest effective_from <= as_of, ties broken by higher version.
        Pass model_id and/or broker to avoid mixing scenarios/brokers for the same instrument."""
        with closing(self.connect()) as db:
            rows = db.execute("SELECT content_json FROM cost_models WHERE instrument=? AND effective_from_utc<=? "
                              "ORDER BY effective_from_utc DESC, version DESC", (instrument.upper(), utc_iso(as_of_utc))).fetchall()
        for r in rows:
            c = json.loads(r["content_json"])
            if (model_id is None or c["model_id"] == model_id) and (broker is None or c["broker"] == broker):
                return c
        return None

    def head_hash(self, table):
        with closing(self.connect()) as db:
            r = db.execute(f"SELECT chain_sha256 FROM {table} ORDER BY rowid DESC LIMIT 1").fetchone()
        return r["chain_sha256"] if r else "GENESIS"

    def verify_integrity(self) -> list[str]:
        """Return a list of problems (empty = consistent). Detects edits, deletions (except of the newest rows
        unless head_hash was recorded externally), replaced triggers and dropped tables."""
        problems = []
        with closing(self.connect()) as db:
            for t in TABLES + ("schema_meta",):
                exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
                if not exists:
                    problems.append(f"{t}: table missing"); continue
                for name, sql in _trigger_sql(t).items():
                    r = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (name,)).fetchone()
                    if not r:
                        problems.append(f"{t}: missing {name}")
                    elif _norm(r["sql"]).replace("IF NOT EXISTS ", "") != _norm(sql):
                        problems.append(f"{t}: trigger {name} body was changed")
            for t in TABLES:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
                    continue
                prev = "GENESIS"
                for r in db.execute(f"SELECT rowid, * FROM {t} ORDER BY rowid"):
                    rid = r["rowid"]
                    if _sha(r["content_json"]) != r["content_sha256"]:
                        problems.append(f"{t} rowid {rid}: content hash mismatch")
                    if _chain(prev, r["content_sha256"], r["created_at_utc"]) != r["chain_sha256"]:
                        problems.append(f"{t} rowid {rid}: hash chain broken (row edited, inserted or an earlier row deleted)")
                    prev = r["chain_sha256"]
                    c = json.loads(r["content_json"])
                    if t == "instruments":
                        exp = {"symbol": c["symbol"], "version": c["version"]}
                    elif t == "cost_models":
                        exp = {"model_id": c["model_id"], "version": c["version"], "instrument": c["instrument"],
                               "effective_from_utc": c["effective_from"]}
                    else:
                        iso = lambda s: utc_iso(datetime.fromisoformat(s))
                        exp = {"snapshot_id": c["snapshot_id"], "observed_at_utc": iso(c["observed_at"]),
                               "received_at_utc": iso(c["received_at"]), "instrument": c["instrument"], "session": c["session"],
                               "timeframe": c["timeframe"], "bid": c["bid"], "ask": c["ask"], "source": c["source"],
                               "schema_version": c["schema_version"]}
                    for k, v in exp.items():
                        if r[k] != v:
                            problems.append(f"{t} rowid {rid}: column {k} ({r[k]!r}) differs from hashed content ({v!r})")
        return problems
