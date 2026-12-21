"""Append-only, hash-chained research memory (same tamper-EVIDENT design as Phase 1; not tamper-proof)."""
from __future__ import annotations
import json, sqlite3
from contextlib import closing
from datetime import datetime, timezone, timedelta
import numpy as np
from forex_phase1.storage import ConflictError, _canon, _sha, _chain, _norm, utc_iso
from .classify import classify_outcome

SCHEMA_VERSION = 1
KEYS = {"hypotheses": ("hyp_id", "version"), "predictions": ("prediction_id",), "outcomes": ("prediction_id",)}
STATUSES = {"PROVISIONAL", "VALIDATED", "REGIME_UNSTABLE", "RETIRED"}
HTYPES = {"systematic", "discretionary", "hybrid"}
DIRECTIONS = {"up", "down", "neutral"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS hypotheses(hyp_id TEXT NOT NULL, version INTEGER NOT NULL, status TEXT NOT NULL, htype TEXT NOT NULL,
 content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL, PRIMARY KEY(hyp_id,version));
CREATE TABLE IF NOT EXISTS predictions(prediction_id TEXT PRIMARY KEY, hyp_id TEXT NOT NULL, hyp_version INTEGER NOT NULL, timestamp_utc TEXT NOT NULL,
 instrument TEXT NOT NULL, direction TEXT NOT NULL, horizon_minutes INTEGER NOT NULL, stated_probability REAL NOT NULL, acted_on INTEGER NOT NULL,
 content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL,
 FOREIGN KEY(hyp_id,hyp_version) REFERENCES hypotheses(hyp_id,version));
CREATE TABLE IF NOT EXISTS outcomes(prediction_id TEXT PRIMARY KEY REFERENCES predictions(prediction_id), result TEXT NOT NULL, recorded_at_utc TEXT NOT NULL,
 content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at_utc TEXT NOT NULL, chain_sha256 TEXT NOT NULL);
"""
TABLES = ("hypotheses", "predictions", "outcomes")
class RegistryError(ValueError):
    """A rule of the registry/ledger was violated (status not earned, modification without a pre-registered prediction, outcome too early, ...)."""

def _trig(t):
    out = {f"{t}_no_update": f"CREATE TRIGGER {t}_no_update BEFORE UPDATE ON {t} BEGIN SELECT RAISE(ABORT,'{t} is append-only'); END",
           f"{t}_no_delete": f"CREATE TRIGGER {t}_no_delete BEFORE DELETE ON {t} BEGIN SELECT RAISE(ABORT,'{t} is append-only'); END"}
    if t in KEYS:
        cond = " AND ".join(f"{k}=NEW.{k}" for k in KEYS[t])
        out[f"{t}_no_replace"] = (f"CREATE TRIGGER {t}_no_replace BEFORE INSERT ON {t} WHEN EXISTS(SELECT 1 FROM {t} WHERE {cond}) "
                                  f"BEGIN SELECT RAISE(ABORT,'{t} is append-only: key exists'); END")
    return out

def _dt(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

class ResearchStore:
    def __init__(self, path="forex_phase2.db", clock=None):
        self.path = str(path); self.clock = clock or (lambda: datetime.now(timezone.utc))
        with closing(self.connect()) as db:
            db.executescript(SCHEMA)
            for t in TABLES + ("schema_meta",):
                for sql in _trig(t).values(): db.execute(sql.replace("CREATE TRIGGER", "CREATE TRIGGER IF NOT EXISTS", 1))
            if not db.execute("SELECT 1 FROM schema_meta WHERE key='schema_version'").fetchone():
                db.execute("INSERT INTO schema_meta VALUES('schema_version',?)", (str(SCHEMA_VERSION),))
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.path, isolation_level=None); db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON"); db.execute("PRAGMA recursive_triggers=ON"); return db

    def _append(self, table, key_vals, row, content):
        cj = _canon(content); sha = _sha(cj); created = utc_iso(self.clock())
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                where = " AND ".join(f"{c}=?" for c in KEYS[table]); ex = db.execute(f"SELECT content_sha256 FROM {table} WHERE {where}", key_vals).fetchone()
                if ex:
                    db.execute("ROLLBACK")
                    if ex["content_sha256"] == sha: return "unchanged"
                    raise ConflictError(f"{table} {key_vals} already exists with different content; records are append-only")
                prev = db.execute(f"SELECT chain_sha256 FROM {table} ORDER BY rowid DESC LIMIT 1").fetchone()
                full = {**row, "content_json": cj, "content_sha256": sha, "created_at_utc": created, "chain_sha256": _chain(prev["chain_sha256"] if prev else "GENESIS", sha, created)}
                db.execute(f"INSERT INTO {table}({','.join(full)}) VALUES({','.join('?' * len(full))})", list(full.values())); db.execute("COMMIT"); return "inserted"
            except ConflictError: raise
            except BaseException:
                if db.in_transaction: db.execute("ROLLBACK")
                raise

    # ---------------- hypotheses (L4)
    def get_hypothesis(self, hyp_id, version=None):
        with closing(self.connect()) as db:
            q = "SELECT content_json FROM hypotheses WHERE hyp_id=?" + (" AND version=?" if version else "") + " ORDER BY version DESC LIMIT 1"
            r = db.execute(q, (hyp_id, version) if version else (hyp_id,)).fetchone()
        return json.loads(r["content_json"]) if r else None

    def save_hypothesis(self, h: dict) -> str:
        for k in ("hyp_id", "version", "type", "statement", "conditions", "target_rule", "invalidation_rule", "status", "evidence", "modification_log"):
            if k not in h: raise RegistryError(f"hypothesis missing field {k!r}")
        if h["type"] not in HTYPES: raise RegistryError(f"type must be one of {sorted(HTYPES)}")
        if h["status"] not in STATUSES: raise RegistryError(f"status must be one of {sorted(STATUSES)}")
        if h["type"] != "systematic" and not h.get("rationale"): raise RegistryError("discretionary/hybrid hypotheses need a written 'rationale'")
        ev = h["evidence"]; prev = self.get_hypothesis(h["hyp_id"])
        same = prev is not None and prev["version"] == h["version"]
        if same: return self._append("hypotheses", (h["hyp_id"], h["version"]), {"hyp_id": h["hyp_id"], "version": h["version"], "status": h["status"], "htype": h["type"]}, h)
        if prev is None and h["version"] != 1: raise RegistryError("first version must be 1")
        if prev is not None:
            if h["version"] != prev["version"] + 1: raise RegistryError(f"next version must be {prev['version'] + 1}")
            m = h["modification_log"][-1] if h["modification_log"] else {}
            if m.get("version") != h["version"] or not m.get("reason"): raise RegistryError("new version needs a modification_log entry for that version, with a reason")
            changed = any(prev[k] != h[k] for k in ("statement", "conditions", "target_rule", "invalidation_rule"))
            if changed:
                imp = m.get("expected_improvement")
                if not m.get("prediction_before_test") or not isinstance(imp, dict) or not imp.get("metric") or imp.get("amount") is None:
                    raise RegistryError("rule change refused: the modification needs a pre-registered prediction_before_test and expected_improvement {metric, amount}")
            if prev["status"] == "RETIRED": raise RegistryError("RETIRED hypotheses cannot be modified; register a new hypothesis id")
        if h["status"] == "VALIDATED":
            ci = (ev.get("expectancy_after_costs") or {}).get("ci_95")
            if not (ev.get("sample_n", 0) >= 30 and ev.get("out_of_sample_n", 0) >= 30 and ci and ci[0] > 0 and h.get("preregistration_ids")):
                raise RegistryError("VALIDATED is earned: needs sample_n>=30, out_of_sample_n>=30, expectancy_after_costs ci_95 lower bound > 0 and preregistration_ids")
        return self._append("hypotheses", (h["hyp_id"], h["version"]), {"hyp_id": h["hyp_id"], "version": h["version"], "status": h["status"], "htype": h["type"]}, h)

    # ---------------- predictions (L6)
    def save_prediction(self, p: dict) -> str:
        for k in ("prediction_id", "hyp_id", "hyp_version", "timestamp_utc", "instrument", "direction", "horizon_minutes", "stated_probability",
                  "expected_counterfactual", "falsifiers_i_expect_to_see_if_wrong", "acted_on"):
            if k not in p: raise RegistryError(f"prediction missing field {k!r}")
        h = self.get_hypothesis(p["hyp_id"], p["hyp_version"])
        if h is None: raise RegistryError("unknown hypothesis version")
        if h["status"] == "RETIRED": raise RegistryError("hypothesis is RETIRED; no new predictions")
        if p["direction"] not in DIRECTIONS: raise RegistryError("direction must be up/down/neutral")
        if not (isinstance(p["horizon_minutes"], int) and p["horizon_minutes"] > 0): raise RegistryError("horizon_minutes must be a positive integer")
        if not (0.0 <= p["stated_probability"] <= 1.0): raise RegistryError("stated_probability must be within [0,1]")
        ts = _dt(p["timestamp_utc"]); now = self.clock()
        if ts.tzinfo is None: raise RegistryError("timestamp_utc must be timezone-aware")
        if ts > now + timedelta(seconds=60): raise RegistryError("prediction timestamp is in the future")
        if not p["falsifiers_i_expect_to_see_if_wrong"]: raise RegistryError("state in advance what you expect to see if wrong")
        cf = p["expected_counterfactual"]; ref = cf.get("reference_price")
        if cf.get("type") == "target_before_invalidation":
            t, i = cf["target_level"], cf["invalidation_level"]
            if p["direction"] == "up" and not (t > ref > i): raise RegistryError("up call needs target > reference > invalidation")
            if p["direction"] == "down" and not (t < ref < i): raise RegistryError("down call needs target < reference < invalidation")
            if p["direction"] == "neutral": raise RegistryError("neutral calls use the stay_within rule")
        elif cf.get("type") == "stay_within":
            if p["direction"] != "neutral" or not cf.get("band_pips", 0) > 0: raise RegistryError("stay_within is for neutral calls and needs band_pips > 0")
        else: raise RegistryError("unknown counterfactual type")
        if not p["acted_on"] and not p.get("reason_not_acted"): raise RegistryError("shadow-book entries need reason_not_acted")
        ev = h["evidence"]
        if p["acted_on"] and (ev.get("sample_n", 0) < 30 or ev.get("out_of_sample_n", 0) < 1):
            raise RegistryError("INSUFFICIENT EVIDENCE: hypothesis has sample_n<30 or no out-of-sample data; it may only be logged as shadow (acted_on=false)")
        return self._append("predictions", (p["prediction_id"],), {"prediction_id": p["prediction_id"], "hyp_id": p["hyp_id"], "hyp_version": p["hyp_version"],
            "timestamp_utc": utc_iso(ts), "instrument": p["instrument"], "direction": p["direction"], "horizon_minutes": p["horizon_minutes"],
            "stated_probability": p["stated_probability"], "acted_on": int(p["acted_on"])}, {**p, "timestamp_utc": utc_iso(ts)})

    def get_prediction(self, pid):
        with closing(self.connect()) as db: r = db.execute("SELECT content_json FROM predictions WHERE prediction_id=?", (pid,)).fetchone()
        return json.loads(r["content_json"]) if r else None

    # ---------------- outcomes (L7)
    def record_outcome(self, prediction_id, bars: dict, pip: float, costs: dict | None = None) -> dict:
        p = self.get_prediction(prediction_id)
        if p is None: raise RegistryError("unknown prediction")
        end = _dt(p["timestamp_utc"]) + timedelta(minutes=p["horizon_minutes"]); now = self.clock()
        if now < end: raise RegistryError(f"horizon has not finished (ends {utc_iso(end)}); outcomes are recorded after the horizon")
        res = classify_outcome(p["expected_counterfactual"], p["direction"], bars, p["horizon_minutes"], pip)
        content = {"prediction_id": prediction_id, "outcome_recorded_at": utc_iso(now), "result": res["result"], "realized_move_pips": res["realized_move_pips"],
                   "max_adverse_excursion_pips": res["mae_pips"], "max_favorable_excursion_pips": res["mfe_pips"], "time_to_event_min": res["time_to_event_min"],
                   "realized_r_multiple_gross": res["realized_r"], "costs_applied": costs or {}, "was_horizon_clean": res["coverage"] >= 0.95, "coverage": res["coverage"]}
        st = self._append("outcomes", (prediction_id,), {"prediction_id": prediction_id, "result": res["result"], "recorded_at_utc": utc_iso(now)}, content)
        if st == "unchanged": raise RegistryError("an outcome already exists for this prediction")
        return content

    # ---------------- calibration (read-only)
    def calibration_report(self, bucket=0.1, shadow_only=None):
        """Stated probability vs realised confirmation rate (ambiguous counts as not confirmed), Brier score, and counts."""
        with closing(self.connect()) as db:
            rows = db.execute("SELECT p.stated_probability sp, p.acted_on ao, o.result res FROM predictions p JOIN outcomes o USING(prediction_id)").fetchall()
        rows = [r for r in rows if shadow_only is None or bool(r["ao"]) != shadow_only]
        if not rows: return {"n": 0, "brier": None, "buckets": []}
        sp = np.array([r["sp"] for r in rows]); y = np.array([r["res"] == "confirmation" for r in rows], float)
        out = []
        idx = np.minimum(np.floor(sp / bucket + 1e-9).astype(int), int(round(1 / bucket)) - 1)
        for k in sorted(set(idx)):
            m = idx == k; lo = k * bucket
            out.append(dict(bucket=f"{lo:.2f}-{lo + bucket:.2f}", n=int(m.sum()), stated=float(sp[m].mean()), realised=float(y[m].mean())))
        return {"n": len(rows), "brier": float(((sp - y) ** 2).mean()), "ambiguous": int(sum(r["res"] == "ambiguous" for r in rows)), "buckets": out}

    def shadow_vs_acted(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT p.acted_on ao, o.result res FROM predictions p JOIN outcomes o USING(prediction_id)").fetchall()
        out = {}
        for k, name in ((1, "acted_on"), (0, "shadow")):
            rr = [r["res"] for r in rows if r["ao"] == k]
            out[name] = dict(n=len(rr), confirmation=sum(x == "confirmation" for x in rr), falsification=sum(x == "falsification" for x in rr), ambiguous=sum(x == "ambiguous" for x in rr))
        return out

    # ---------------- integrity
    def head_hash(self, table):
        with closing(self.connect()) as db: r = db.execute(f"SELECT chain_sha256 FROM {table} ORDER BY rowid DESC LIMIT 1").fetchone()
        return r["chain_sha256"] if r else "GENESIS"

    def verify_integrity(self):
        problems = []
        with closing(self.connect()) as db:
            for t in TABLES + ("schema_meta",):
                if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone(): problems.append(f"{t}: table missing"); continue
                for name, sql in _trig(t).items():
                    r = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (name,)).fetchone()
                    if not r: problems.append(f"{t}: missing {name}")
                    elif _norm(r["sql"]).replace("IF NOT EXISTS ", "") != _norm(sql): problems.append(f"{t}: trigger {name} body was changed")
            for t in TABLES:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone(): continue
                prev = "GENESIS"
                for r in db.execute(f"SELECT rowid, * FROM {t} ORDER BY rowid"):
                    if _sha(r["content_json"]) != r["content_sha256"]: problems.append(f"{t} rowid {r['rowid']}: content hash mismatch")
                    if _chain(prev, r["content_sha256"], r["created_at_utc"]) != r["chain_sha256"]: problems.append(f"{t} rowid {r['rowid']}: hash chain broken")
                    prev = r["chain_sha256"]; c = json.loads(r["content_json"])
                    cols = {"hypotheses": {"hyp_id": c.get("hyp_id"), "version": c.get("version"), "status": c.get("status"), "htype": c.get("type")},
                            "predictions": {"prediction_id": c.get("prediction_id"), "direction": c.get("direction"), "horizon_minutes": c.get("horizon_minutes"),
                                            "stated_probability": c.get("stated_probability"), "acted_on": int(c.get("acted_on", 0)), "instrument": c.get("instrument")},
                            "outcomes": {"prediction_id": c.get("prediction_id"), "result": c.get("result")}}[t]
                    for k, v in cols.items():
                        if r[k] != v: problems.append(f"{t} rowid {r['rowid']}: column {k} ({r[k]!r}) differs from hashed content ({v!r})")
        return problems
