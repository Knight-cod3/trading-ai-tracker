"""Nightly session review: one markdown file summarising the day, the honesty of the probabilities, drift, gate status and integrity."""
from __future__ import annotations
import numpy as np
from datetime import datetime
from forex_phase3 import reliability_table, ece
def nightly_review(scores: list, standings: dict, gate_reports: dict, integrity: list, as_of: datetime, halted: bool, overrides: list = ()):
    day = as_of.strftime("%Y-%m-%d"); today = [r for r in scores if r["decision_utc"].startswith(day)]; L = [f"# Session review {day}", ""]
    L.append(f"Kill switch: {'HALTED' if halted else 'running'} · Integrity: {'ok' if not integrity else '; '.join(integrity)}"); L.append("")
    L.append(f"## Today: {len(today)} scored signals"); 
    for r in today[-20:]: L.append(f"- {r['rule']} {r['pair']} {r['direction']}: {'hit' if r['hit']==1 else 'miss' if r['hit']==0 else 'no scored move'} ({r['fw_pips']} pips)")
    L += ["", "## Are the probabilities honest?"]
    for name, s in standings.items():
        if s["n"] >= 30: L.append(f"- {s['label']}: claimed {s['claimed']:.0%}, observed {s['rate']:.1%} over {s['n']} events (95% range {s['ci'][0]:.0%}-{s['ci'][1]:.0%})")
    if not any(s["n"] >= 30 for s in standings.values()): L.append("- No rule has 30 scored events yet, so nothing can be judged.")
    L += ["", "## Gate status"]
    for name, g in gate_reports.items(): L.append(f"- {name}: {g['verdict']}")
    L += ["", "## Drift alarms"] + ([f"- {n}: {s['label']}" for n, s in standings.items() if s["ph"]["alarm"]] or ["- none"])
    L += ["", "## Human overrides today"] + ([f"- {o['rule']}: {o['rationale']}" for o in overrides if o["at_utc"].startswith(day)] or ["- none"])
    return "\n".join(L) + "\n"
