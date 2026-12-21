"""Human decisions on shadow alerts (PASS / WATCH / TAKE) with a mandatory rationale, hash-chained. This is how discretion becomes measurable; the system never acts on them."""
from __future__ import annotations
from datetime import datetime, timezone
from .chainlog import ChainLog
class OverrideLog:
    def __init__(self, path, clock=None): self.log = ChainLog(path); self.clock = clock or (lambda: datetime.now(timezone.utc))
    def record(self, rule, prediction_id, decision, rationale, by="human"):
        if decision not in ("PASS", "WATCH", "TAKE"): raise ValueError("decision must be PASS, WATCH or TAKE")
        if not rationale or len(rationale.strip()) < 10: raise ValueError("a rationale is required")
        return self.log.append(dict(rule=rule, prediction_id=prediction_id, decision=decision, rationale=rationale, by=by, at_utc=self.clock().isoformat()))
    def rows(self): return self.log.rows()
    def verify(self): return self.log.verify()
