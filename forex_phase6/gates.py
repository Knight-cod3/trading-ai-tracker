"""Evidence gates for a shadow rule. All thresholds are declared here, in advance. A rule must pass EVERY gate before a human may promote it to the next stage."""
from __future__ import annotations
import numpy as np, pandas as pd
from forex_phase3 import ece
from forex_phase3.bootstrap import day_cluster_pvalue
GATE_DEFAULTS = dict(min_days=90, min_events=300, calibration_tol=0.03, edge_alpha=0.05, quarters_share=0.6, max_unofficial_share=0.05, net_must_be_positive=True)

def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return c - h, c + h

def evaluate_rule(rows: list, claimed: float, rc_p: float | None = None, drift_alarm: bool = False, cfg=None):
    """rows = scorebook rows for ONE rule and ONE book. Returns dict(gates=[...], all_pass, verdict)."""
    c = dict(GATE_DEFAULTS, **(cfg or {})); G = []
    def gate(name, ok, detail): G.append(dict(gate=name, passed=bool(ok), detail=detail))
    allr = [r for r in rows]; off = [r for r in rows if r.get("official") and r.get("hit") is not None]; n = len(off)
    days = sorted({r["decision_utc"][:10] for r in off}); span = (pd.Timestamp(days[-1]) - pd.Timestamp(days[0])).days if len(days) > 1 else 0
    gate("Enough history", span >= c["min_days"], f"{span} days of shadow record (need {c['min_days']})")
    gate("Enough events", n >= c["min_events"], f"{n} scored official events (need {c['min_events']})")
    unoff = (len(allr) - len(off)) / len(allr) if allr else 0
    gate("Predictions logged before outcomes", bool(allr) and unoff <= c["max_unofficial_share"], f"{unoff:.1%} of signals were logged late or unscored-by-lateness (limit {c['max_unofficial_share']:.0%})")
    if n:
        hit = np.array([r["hit"] for r in off], float); k = int(hit.sum()); lo, hi = wilson(k, n); rate = k / n
        gate("Probability statements are honest", lo - c["calibration_tol"] <= claimed <= hi + c["calibration_tol"] and rate >= claimed - c["calibration_tol"], f"claimed {claimed:.1%}, observed {rate:.1%} (95% range {lo:.1%}-{hi:.1%})")
        p = day_cluster_pvalue(hit, np.array([r["decision_utc"][:10] for r in off]), null=0.5, B=5000)
        gate("Beats 50% on its own", p < c["edge_alpha"], f"cluster-bootstrap p={p:.3f}")
        gate("Beats 50% after accounting for all rules tracked", rc_p is not None and rc_p < c["edge_alpha"], "reality-check p not available yet" if rc_p is None else f"reality-check p={rc_p:.3f} (best of all tracked rules)")
        q = pd.PeriodIndex(pd.to_datetime([r["decision_utc"][:10] for r in off]), freq="Q"); byq = pd.Series(hit, index=q).groupby(level=0).mean(); share = float((byq > 0.5).mean()) if len(byq) else 0.0
        gate("Positive in most quarters", len(byq) >= 3 and share >= c["quarters_share"], f"{share:.0%} of {len(byq)} quarters above 50%")
        nets = [r["net_pips"] for r in off if r.get("net_pips") is not None]
        if c["net_must_be_positive"]:
            if len(nets) >= 30:
                dm = pd.Series(nets).groupby([r["decision_utc"][:10] for r in off if r.get("net_pips") is not None]).sum() / pd.Series(nets).groupby([r["decision_utc"][:10] for r in off if r.get("net_pips") is not None]).count()
                rng = np.random.default_rng(1); bs = [dm.values[rng.integers(0, len(dm), len(dm))].mean() for _ in range(3000)]; lo_net = float(np.percentile(bs, 2.5))
                gate("Profitable after executable spreads", lo_net > 0, f"mean net {np.mean(nets):+.2f} pips/trade, 95% lower bound {lo_net:+.2f}")
            else: gate("Profitable after executable spreads", False, "too few events with net pips")
    else:
        for nm in ("Probability statements are honest", "Beats 50% on its own", "Beats 50% after accounting for all rules tracked", "Positive in most quarters", "Profitable after executable spreads"): gate(nm, False, "no scored events yet")
    gate("No drift alarm", not drift_alarm, "drift alarm is active" if drift_alarm else "none")
    ok = all(g["passed"] for g in G)
    return dict(gates=G, all_pass=ok, verdict="eligible for human review" if ok else "not eligible: " + "; ".join(g["gate"] for g in G if not g["passed"]))
