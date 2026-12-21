"""Stage ledger. A rule moves SHADOW -> OBSERVATION_LIVE -> CANDIDATE (or RETIRED). Rules:
 - only a human may promote or retire; every move carries a rationale and the gate report it relied on
 - promotion needs a passing gate report (no override: if the evidence is not there the move is refused)
 - OBSERVATION_LIVE needs >=90 days as SHADOW; CANDIDATE needs >=90 days as OBSERVATION_LIVE (spec: observation-only live for at least 3 months)
 - paper and live are separate books and are never pooled
 - RETIRED is final."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from .chainlog import ChainLog
ORDER = ["SHADOW", "OBSERVATION_LIVE", "CANDIDATE"]; MIN_DAYS_IN_STAGE = 90
class StageError(ValueError): pass
class StageLedger:
    def __init__(self, path, clock=None): self.log = ChainLog(path); self.clock = clock or (lambda: datetime.now(timezone.utc))
    def state(self, rule):
        s = [r for r in self.log.rows() if r["rule"] == rule]; return (s[-1]["stage"], s[-1]["at_utc"]) if s else (None, None)
    def register(self, rule, by="system"):
        if self.state(rule)[0]: raise StageError("already registered")
        return self.log.append(dict(rule=rule, stage="SHADOW", book="paper", by=by, rationale="registered", gate_report=None, at_utc=self.clock().isoformat()))
    def move(self, rule, new_stage, by, rationale, gate_report):
        cur, since = self.state(rule)
        if cur is None: raise StageError("unknown rule")
        if cur == "RETIRED": raise StageError("RETIRED is final")
        if by != "human": raise StageError("only a human can promote or retire a rule")
        if not rationale or len(rationale.strip()) < 20: raise StageError("a written rationale (at least a sentence) is required")
        if new_stage == "RETIRED": return self.log.append(dict(rule=rule, stage="RETIRED", book="paper", by=by, rationale=rationale, gate_report=gate_report, at_utc=self.clock().isoformat()))
        if new_stage not in ORDER or ORDER.index(new_stage) != ORDER.index(cur) + 1: raise StageError(f"cannot move {cur} -> {new_stage}; stages go one step at a time")
        if not gate_report or not gate_report.get("all_pass"): raise StageError("promotion refused: the gate report does not pass every gate")
        if self.clock() - datetime.fromisoformat(since) < timedelta(days=MIN_DAYS_IN_STAGE): raise StageError(f"promotion refused: needs {MIN_DAYS_IN_STAGE} days in {cur}")
        return self.log.append(dict(rule=rule, stage=new_stage, book="live_observation" if new_stage == "OBSERVATION_LIVE" else "paper", by=by, rationale=rationale, gate_report=gate_report, at_utc=self.clock().isoformat()))
    def assert_not_pooled(self, rows):
        books = {r.get("book", "paper") for r in rows}
        if len(books) > 1: raise StageError(f"paper and live results must not be pooled (got {sorted(books)})")
    def verify(self): return self.log.verify()
