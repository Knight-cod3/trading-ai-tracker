"""Append-only, hash-chained tables for attributions, knowledge-base claims and queue events (same tamper-EVIDENT design as Phases 1-2)."""
from __future__ import annotations
import json, sqlite3, re
from contextlib import closing
from datetime import datetime, timezone
from forex_phase1.storage import ConflictError, _canon, _sha, _chain, _norm, utc_iso

KEYS = {"attributions": ("attribution_id",), "kb_claims": ("claim_id", "version"), "queue_events": ("event_id",)}
SCHEMA = """
CREATE TABLE IF NOT EXISTS attributions(attribution_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL, source TEXT NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS kb_claims(claim_id TEXT NOT NULL, version INTEGER NOT NULL, source_type TEXT NOT NULL, rung TEXT NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL, PRIMARY KEY(claim_id,version));
CREATE TABLE IF NOT EXISTS queue_events(event_id TEXT PRIMARY KEY, item_id TEXT NOT NULL, state TEXT NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL);
"""
TABLES = tuple(KEYS)
RUNGS = ("anecdote_or_demonstration", "in_sample_backtest", "out_of_sample_or_live_net_of_costs", "independently_audited", "peer_reviewed_population_evidence", "our_pre_registered_test")
SOURCE_TYPES = {"educator_claim", "our_test", "external_source"}
STATES = ("PENDING_HUMAN_REVIEW", "APPROVED", "REJECTED", "PREREGISTERED", "DUPLICATE_FLAGGED")
TRANSITIONS = {None: {"PENDING_HUMAN_REVIEW", "DUPLICATE_FLAGGED"}, "DUPLICATE_FLAGGED": {"PENDING_HUMAN_REVIEW", "REJECTED"},
               "PENDING_HUMAN_REVIEW": {"APPROVED", "REJECTED"}, "APPROVED": {"PREREGISTERED", "REJECTED"}, "PREREGISTERED": set(), "REJECTED": set()}
class QueueError(ValueError): pass

def _trig(t):
    c = " AND ".join(f"{k}=NEW.{k}" for k in KEYS[t])
    return {f"{t}_no_update": f"CREATE TRIGGER {t}_no_update BEFORE UPDATE ON {t} BEGIN SELECT RAISE(ABORT,'{t} is append-only'); END",
            f"{t}_no_delete": f"CREATE TRIGGER {t}_no_delete BEFORE DELETE ON {t} BEGIN SELECT RAISE(ABORT,'{t} is append-only'); END",
            f"{t}_no_replace": f"CREATE TRIGGER {t}_no_replace BEFORE INSERT ON {t} WHEN EXISTS(SELECT 1 FROM {t} WHERE {c}) BEGIN SELECT RAISE(ABORT,'{t} is append-only: key exists'); END"}

def _words(s): return set(re.findall(r"[a-z0-9]+", s.lower())) - {"the", "a", "of", "to", "in", "and", "or", "is", "at", "on", "for", "after", "before"}

class Phase4Store:
    def __init__(self, path="forex_phase4.db", clock=None):
        self.path = str(path); self.clock = clock or (lambda: datetime.now(timezone.utc))
        with closing(self.connect()) as db:
            db.executescript(SCHEMA)
            for t in TABLES:
                for sql in _trig(t).values(): db.execute(sql.replace("CREATE TRIGGER", "CREATE TRIGGER IF NOT EXISTS", 1))
    def connect(self):
        db = sqlite3.connect(self.path, isolation_level=None); db.row_factory = sqlite3.Row; db.execute("PRAGMA recursive_triggers=ON"); return db
    def _append(self, table, key_vals, row, content):
        cj = _canon(content); sha = _sha(cj); created = utc_iso(self.clock())
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                w = " AND ".join(f"{c}=?" for c in KEYS[table]); ex = db.execute(f"SELECT content_sha256 FROM {table} WHERE {w}", key_vals).fetchone()
                if ex:
                    db.execute("ROLLBACK")
                    if ex["content_sha256"] == sha: return "unchanged"
                    raise ConflictError(f"{table} {key_vals} exists with different content")
                prev = db.execute(f"SELECT chain_sha256 FROM {table} ORDER BY rowid DESC LIMIT 1").fetchone()
                full = {**row, "content_json": cj, "content_sha256": sha, "created_at_utc": created, "chain_sha256": _chain(prev["chain_sha256"] if prev else "GENESIS", sha, created)}
                db.execute(f"INSERT INTO {table}({','.join(full)}) VALUES({','.join('?' * len(full))})", list(full.values())); db.execute("COMMIT"); return "inserted"
            except ConflictError: raise
            except BaseException:
                if db.in_transaction: db.execute("ROLLBACK")
                raise
    # ---- attributions
    def save_attribution(self, att: dict, source: str, validation_problems: list | None = None):
        """Only attributions that passed validate_attribution (empty problem list) are stored. source = 'baseline' or 'llm'."""
        if validation_problems: raise ValueError("attribution failed validation: " + "; ".join(validation_problems))
        return self._append("attributions", (att["attribution_id"],), {"attribution_id": att["attribution_id"], "prediction_id": att["prediction_id"], "source": source}, att)
    # ---- knowledge base
    def save_claim(self, c: dict):
        for k in ("claim_id", "version", "source_type", "statement", "rung", "provenance"):
            if k not in c: raise ValueError(f"claim missing {k}")
        if c["source_type"] not in SOURCE_TYPES: raise ValueError("bad source_type")
        if c["rung"] not in RUNGS: raise ValueError(f"rung must be one of {RUNGS}")
        if c["source_type"] == "educator_claim" and c["rung"] not in ("anecdote_or_demonstration", "in_sample_backtest"):
            raise ValueError("an educator's own claim cannot sit above the in-sample rung until independently tested")
        return self._append("kb_claims", (c["claim_id"], c["version"]), {"claim_id": c["claim_id"], "version": c["version"], "source_type": c["source_type"], "rung": c["rung"]}, c)
    def search_claims(self, query):
        q = _words(query)
        with closing(self.connect()) as db: rows = [json.loads(r["content_json"]) for r in db.execute("SELECT content_json FROM kb_claims ORDER BY rowid")]
        latest = {}
        for r in rows: latest[r["claim_id"]] = r
        return sorted([r for r in latest.values() if q & _words(r["statement"] + " " + " ".join(r.get("tags", [])))], key=lambda r: -len(q & _words(r["statement"] + " " + " ".join(r.get("tags", [])))))
    # ---- hypothesis queue
    def queue_state(self, item_id):
        with closing(self.connect()) as db: r = db.execute("SELECT state FROM queue_events WHERE item_id=? ORDER BY rowid DESC LIMIT 1", (item_id,)).fetchone()
        return r["state"] if r else None
    def submit_idea(self, item_id, statement, rationale, proposed_by, expected_effect: dict, registry_statements: list[tuple[str, str, str]] = ()):
        """New hypothesis ideas enter a human review queue. expected_effect must be falsifiable: {metric, amount, comparison}. registry_statements = [(hyp_id, status, statement)]
        for the duplicate check: an idea that resembles an existing/RETIRED hypothesis is flagged, not silently queued."""
        if proposed_by not in ("llm", "human", "analysis"): raise QueueError("proposed_by must be llm/human/analysis")
        if not statement or not rationale: raise QueueError("statement and rationale are required")
        if not all(expected_effect.get(k) is not None for k in ("metric", "amount", "comparison")): raise QueueError("idea rejected: needs a falsifiable expected effect {metric, amount, comparison}; 'this might help' is not accepted")
        w = _words(statement); dup = []
        for hid, status, s in registry_statements:
            o = _words(s); j = len(w & o) / max(1, len(w | o))
            if j >= 0.5: dup.append(dict(hyp_id=hid, status=status, similarity=round(j, 2)))
        state = "DUPLICATE_FLAGGED" if dup else "PENDING_HUMAN_REVIEW"
        return self._event(item_id, state, dict(statement=statement, rationale=rationale, proposed_by=proposed_by, expected_effect=expected_effect, similar_existing=dup, counts_toward_search_burden=True))
    def advance(self, item_id, new_state, by: str, note: str, prereg_id: str | None = None):
        cur = self.queue_state(item_id)
        if cur is None: raise QueueError("unknown item")
        if new_state not in TRANSITIONS[cur]: raise QueueError(f"cannot move {cur} -> {new_state}")
        if new_state in ("APPROVED", "REJECTED", "PREREGISTERED") and by != "human": raise QueueError("only a human can approve, reject or pre-register an idea; the LLM may only propose")
        if new_state == "PREREGISTERED" and not prereg_id: raise QueueError("PREREGISTERED needs the pre-registration id")
        return self._event(item_id, new_state, dict(by=by, note=note, prereg_id=prereg_id))
    def _event(self, item_id, state, content):
        with closing(self.connect()) as db: n = db.execute("SELECT COUNT(*) c FROM queue_events WHERE item_id=?", (item_id,)).fetchone()["c"]
        eid = f"{item_id}#{n + 1}"; return self._append("queue_events", (eid,), {"event_id": eid, "item_id": item_id, "state": state}, dict(content, item_id=item_id, state=state, event_id=eid))
    def search_burden(self):
        """Number of distinct ideas that entered the queue (every one adds to the multiple-testing burden used by the Phase 3 gauntlet)."""
        with closing(self.connect()) as db: return db.execute("SELECT COUNT(DISTINCT item_id) c FROM queue_events").fetchone()["c"]
    def pending(self):
        with closing(self.connect()) as db: ids = [r["item_id"] for r in db.execute("SELECT DISTINCT item_id FROM queue_events")]
        return [i for i in ids if self.queue_state(i) in ("PENDING_HUMAN_REVIEW", "DUPLICATE_FLAGGED", "APPROVED")]
    def verify_integrity(self):
        problems = []
        with closing(self.connect()) as db:
            for t in TABLES:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone(): problems.append(f"{t}: table missing"); continue
                for n, sql in _trig(t).items():
                    r = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (n,)).fetchone()
                    if not r: problems.append(f"{t}: missing {n}")
                    elif _norm(r["sql"]).replace("IF NOT EXISTS ", "") != _norm(sql): problems.append(f"{t}: trigger {n} changed")
                prev = "GENESIS"
                for r in db.execute(f"SELECT rowid, * FROM {t} ORDER BY rowid"):
                    if _sha(r["content_json"]) != r["content_sha256"]: problems.append(f"{t} rowid {r['rowid']}: content hash mismatch")
                    if _chain(prev, r["content_sha256"], r["created_at_utc"]) != r["chain_sha256"]: problems.append(f"{t} rowid {r['rowid']}: hash chain broken")
                    prev = r["chain_sha256"]
        return problems
