"""Kill switch: any one of three conditions halts new predictions and alerts. Resuming needs a human."""
from __future__ import annotations
import os
from datetime import datetime, timezone
from .chainlog import ChainLog
class KillSwitch:
    def __init__(self, flag_path, log_path, max_stale_feeds=1, drawdown_pips=None, clock=None):
        self.flag, self.log = flag_path, ChainLog(log_path); self.max_stale = max_stale_feeds; self.dd = drawdown_pips; self.clock = clock or (lambda: datetime.now(timezone.utc))
    def halted(self): return os.path.exists(self.flag)
    def reasons(self):
        r = self.log.rows(); return r[-1]["reasons"] if r and r[-1]["event"] == "halt" else []
    def check(self, feed_status: list, cum_net_pips: float | None = None):
        """Call every tick. Returns list of reasons that trigger a halt (and halts)."""
        why = []
        stale = [f["pair"] for f in feed_status if f.get("stale")]
        if len(stale) >= self.max_stale: why.append(f"DATA_DEGRADED: stale feed(s) {', '.join(stale)}")
        if self.dd is not None and cum_net_pips is not None and cum_net_pips <= -abs(self.dd): why.append(f"drawdown {cum_net_pips:.1f} pips breached the {self.dd} pip limit")
        if why and not self.halted(): self.halt(why)
        return why
    def halt(self, reasons, by="system"):
        open(self.flag, "w").write("HALTED\n"); self.log.append(dict(event="halt", by=by, reasons=list(reasons), at_utc=self.clock().isoformat()))
    def resume(self, by, rationale):
        if by != "human": raise PermissionError("only a human can resume")
        if not rationale or len(rationale.strip()) < 10: raise ValueError("a rationale is required to resume")
        if os.path.exists(self.flag): os.remove(self.flag)
        self.log.append(dict(event="resume", by=by, reasons=[rationale], at_utc=self.clock().isoformat()))
