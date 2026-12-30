"""Shadow runner over the whole rule library: writes each signal to the Phase 2 prediction ledger BEFORE the outcome (acted_on=false), settles after the horizon,
keeps an append-only hash-chained scorebook (direction hit + gross/net pips at executable bid/ask), and applies a multiple-testing correction across all rules."""
from __future__ import annotations
import json, hashlib, os, math, contextlib, numpy as np
from datetime import datetime, timedelta, timezone, date
from forex_phase2 import ResearchStore, RegistryError
from forex_study.sim import PIP
from forex_phase3.multitest import bh_qvalues
from .library import LIB, detect_all, score_signal, CONTROL_HYP
from .monitors import page_hinkley, sprt, wilson

LATE_LOG_MIN = 10
def _iso(dt): return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
def _sha(s): return hashlib.sha256(s.encode()).hexdigest()

def binom_p_greater(k, n, p0=0.5):
    """One-sided exact binomial p-value for >= k hits of n at rate p0."""
    if n == 0: return 1.0
    from math import comb
    return float(sum(comb(n, j) * p0 ** j * (1 - p0) ** (n - j) for j in range(k, n + 1))) if n <= 400 else float(0.5 * math.erfc(((k - 0.5 - n * p0) / math.sqrt(n * p0 * (1 - p0))) / math.sqrt(2)))

class ScoreBook:
    """Append-only jsonl with a hash chain. Tamper-evident, not tamper-proof: copy the head hash somewhere outside this file."""
    def __init__(self, path): self.path = path
    def rows(self):
        if not os.path.exists(self.path): return []
        return [json.loads(x) for x in open(self.path).read().splitlines() if x.strip()]
    def head(self):
        r = self.rows(); return r[-1]["chain"] if r else "GENESIS"
    def append(self, rec):
        prev = self.head(); body = json.dumps(rec, sort_keys=True, default=str); rec = dict(rec, prev=prev, chain=_sha(prev + body))
        with open(self.path, "a") as f: f.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
    def verify(self):
        prev = "GENESIS"; probs = []
        for k, r in enumerate(self.rows()):
            core = {a: b for a, b in r.items() if a not in ("prev", "chain")}
            if r["prev"] != prev or r["chain"] != _sha(prev + json.dumps(core, sort_keys=True, default=str)): probs.append(f"scorebook row {k}: chain broken")
            prev = r["chain"]
        return probs

class ShadowRunner:
    def __init__(self, db_path, score_path, bars: dict, notifier, clock, EV, seed_from="forex_phase2.db", start: date = date(2026, 12, 12), only=None, killswitch=None):
        self.killswitch = killswitch; self.store = ResearchStore(db_path, clock=clock); self.scores = ScoreBook(score_path); self.bars = bars; self.n = notifier; self.clock = clock; self.EV = EV; self.start = start
        self.rules = {k: v for k, v in LIB.items() if only is None or k in only}
        src = ResearchStore(seed_from) if seed_from and os.path.exists(seed_from) else None
        for r in self.rules.values():
            if r.tier == "promising" and src:
                for ver in range(1, r.hyp_version + 1):
                    if self.store.get_hypothesis(r.hyp_id, ver) is None:
                        h = src.get_hypothesis(r.hyp_id, ver)
                        if h: self.store.save_hypothesis(h)
            elif r.tier != "promising" and self.store.get_hypothesis(r.hyp_id, 1) is None:
                self.store.save_hypothesis(dict(hyp_id=r.hyp_id, version=1, type="systematic", status="PROVISIONAL",
                    statement=f"TRACKING CONTROL ({r.family}): {r.label}. The pre-registered historical test did not support it; tracked live as a control with no claimed edge.",
                    conditions={"role": "control" if r.tier == "control" else "unstable", "family": r.family}, target_rule="see pre-registration", invalidation_rule="see pre-registration",
                    evidence=dict(sample_n=0, out_of_sample_n=0, measure="none claimed", result="control", expectancy_after_costs={"value": None, "ci_95": None}, note="Live shadow tracking only."), modification_log=[]))

    def _pid(self, rule, pair, u, dr): return f"LIVE-{rule}-{pair}-{u.strftime('%Y%m%dT%H%M')}-{dr[0].upper()}"

    def scan(self, as_of: datetime, days_back=3):
        made = []
        for s in detect_all(self.bars, as_of, self.EV, days_back, only=set(self.rules)):
            if s["decision_utc"].date() < self.start or s["decision_utc"].astimezone(timezone.utc).date() < self.start: continue
            r = self.rules[s["rule"]]; pid = self._pid(s["rule"], s["pair"], s["decision_utc"], s["direction"])
            if self.store.get_prediction(pid): continue
            pip = PIP[s["pair"]]; sgn = 1 if s["direction"] == "up" else -1; ref = s["ref"]
            if ref is None or (isinstance(ref, float) and math.isnan(ref)):   # M-models: reference = open of the entry minute
                b = self.bars[s["pair"]]; i = s["index"]; ref = (b.a["bid_o"][i] + b.a["ask_o"][i]) / 2 / pip
                if math.isnan(ref): continue
            refp = ref * pip; band = 3 * pip
            pred = dict(prediction_id=pid, hyp_id=r.hyp_id, hyp_version=r.hyp_version, timestamp_utc=_iso(s["decision_utc"]), instrument=s["pair"], direction=s["direction"], horizon_minutes=s["horizon"],
                stated_probability=r.claimed, expected_counterfactual=dict(type="target_before_invalidation", reference_price=refp, target_level=refp + sgn * band, invalidation_level=refp - sgn * band,
                    note="Primary score is the pre-registered measure in 'score'; this +/-3 pip path rule is secondary."),
                falsifiers_i_expect_to_see_if_wrong=["the called direction does not occur more often than chance", "hit rate in the scorebook is not above 50% after the multiple-testing correction"],
                acted_on=False, reason_not_acted="shadow tracking only: no after-cost edge shown", rule=s["rule"], tier=r.tier, family=r.family, score=s["score"], bar_index=s["index"], pre_move_pips=s.get("pre_move_pips"))
            try: self.store.save_prediction(pred)
            except RegistryError as e: self.n.send("integrity", f"prediction refused {pid}", str(e)); continue
            made.append(pred); self.n.send("signal", f"{r.label} {s['pair']}: call {s['direction']}", f"[{r.tier}] shadow only, horizon {s['horizon']} min", prediction_id=pid, rule=s["rule"])
        return made

    def _cannot_score(self, p, ts, b, e, as_of):
        """Say WHY a call could not be scored yet. A short wait for the final price minute is routine (logged quietly, no push); anything else is an integrity alert."""
        need = ts + timedelta(minutes=p["horizon_minutes"]); feed_end = b.t0 + len(b.a["bid_o"]) - 1
        end_t = datetime.fromtimestamp(feed_end * 60, tz=timezone.utc); short = (need - end_t).total_seconds() / 60; fmt = lambda t: t.strftime("%d %b %H:%M UTC")
        if isinstance(e, IndexError) and short > 0 and (as_of - end_t).total_seconds() / 60 < 45:
            self.n.send("info", f"waiting to score {p['prediction_id']}", f"The price feed for {p['instrument']} ends at {fmt(end_t)} and this call needs prices up to about {fmt(need)} ({short:.0f} min more). Routine: it is retried on the next run and nothing is lost.")
        elif isinstance(e, IndexError) and short > 0:
            self.n.send("integrity", f"cannot score {p['prediction_id']}", f"Still waiting for prices after {(as_of - end_t).total_seconds() / 60:.0f} min: the {p['instrument']} feed ends at {fmt(end_t)} but this call needs data to about {fmt(need)}. Check that the price feed is running.")
        else:
            self.n.send("integrity", f"cannot score {p['prediction_id']}", f"Unexpected error while scoring (feed is up to {fmt(end_t)}, needed {fmt(need)}): {e!r}")

    def settle(self, as_of: datetime):
        done = []
        with contextlib.closing(self.store.connect()) as db: rows = db.execute("SELECT p.content_json, p.created_at_utc FROM predictions p LEFT JOIN outcomes o ON o.prediction_id=p.prediction_id WHERE o.prediction_id IS NULL").fetchall()
        for row in rows:
            p = json.loads(row["content_json"]); ts = datetime.fromisoformat(p["timestamp_utc"].replace("Z", "+00:00"))
            if as_of < ts + timedelta(minutes=p["horizon_minutes"] + 1): continue
            b = self.bars[p["instrument"]]; pip = PIP[p["instrument"]]
            i = b.index_of(ts)   # the stored bar_index is relative to the array that existed when the call was made; the live array slides forward every run, so re-anchor by the decision time
            if i < 0: continue
            shift = i - p["bar_index"]; spec = {k: (v + shift if k in ("start", "end", "index") and isinstance(v, (int, float)) else v) for k, v in p["score"].items()}
            try: sc = score_signal(b, dict(direction=p["direction"], score=spec, index=i), as_of)
            except Exception as e:
                self._cannot_score(p, ts, b, e, as_of); continue
            if sc is None: continue
            H = p["horizon_minutes"]; a = b.a; sl = slice(i, i + H)
            hi = (a["bid_h"][sl] + a["ask_h"][sl]) / 2; lo = (a["bid_l"][sl] + a["ask_l"][sl]) / 2; cl = (a["bid_c"][sl] + a["ask_c"][sl]) / 2
            out = self.store.record_outcome(p["prediction_id"], dict(high=hi, low=lo, close=cl), pip)
            lag = (datetime.fromisoformat(row["created_at_utc"].replace("Z", "+00:00")) - ts).total_seconds() / 60
            rec = dict(prediction_id=p["prediction_id"], rule=p["rule"], tier=p["tier"], family=p["family"], pair=p["instrument"], decision_utc=p["timestamp_utc"], direction=p["direction"],
                       fw_pips=None if sc["fw_pips"] is None else round(sc["fw_pips"], 3), gross_pips=None if sc["gross_pips"] is None else round(sc["gross_pips"], 3),
                       net_pips=None if sc["net_pips"] is None else round(sc["net_pips"], 3), hit=sc["hit"], official=bool(lag <= LATE_LOG_MIN), logged_lag_min=round(lag, 2), path_result=out["result"], coverage=out["coverage"])
            self.scores.append(rec); done.append(rec)
            self.n.send("outcome", f"{p['rule']} {p['instrument']}: {'hit' if sc['hit'] else 'miss' if sc['hit'] == 0 else 'no scored move'}", f"{sc['fw_pips']:+.1f} pips" if sc["fw_pips"] is not None else "", prediction_id=p["prediction_id"], rule=p["rule"])
        return done

    def standings(self):
        rows = self.scores.rows(); out = {}
        for name, r in self.rules.items():
            xs = sorted([x for x in rows if x["rule"] == name and x["official"] and x["hit"] is not None], key=lambda z: z["decision_utc"]); h = [x["hit"] for x in xs]
            n = len(h); k = int(sum(h)); lo, hi = wilson(k, n); nets = [x["net_pips"] for x in xs if x["net_pips"] is not None]; gross = [x["gross_pips"] for x in xs if x["gross_pips"] is not None]
            out[name] = dict(label=r.label, tier=r.tier, family=r.family, n=n, hits=k, rate=(k / n if n else None), ci=(lo, hi), claimed=r.claimed, p=binom_p_greater(k, n), ph=page_hinkley(h, r.claimed) if r.tier == "promising" else dict(alarm=False, n=n, stat=0.0, first_alarm_index=None),
                             sprt=sprt(h, 0.55 if r.tier == "promising" else 0.55), mean_gross=float(np.mean(gross)) if gross else None, mean_net=float(np.mean(nets)) if nets else None, n_net=len(nets),
                             unofficial=sum(1 for x in rows if x["rule"] == name and not x["official"]))
        # Pre-declared 27 Dec 2026 (preregistration/tracker_groups_v1.0.md): rules are corrected within their own group, never across both.
        for k, v in out.items(): v["group"] = "confirmatory" if v["tier"] == "promising" else "exploratory"
        for grp in ("confirmatory", "exploratory"):
            names = [k for k, v in out.items() if v["group"] == grp and v["n"] >= 30]
            if names:
                q = bh_qvalues(np.array([out[k]["p"] for k in names]))
                for k, qq in zip(names, q): out[k]["q"] = float(qq)
            for k in out:
                if out[k]["group"] == grp: out[k]["group_size"] = sum(1 for x in out.values() if x["group"] == grp)
        for k, v in out.items():
            v.setdefault("q", None); v["flag"] = bool(v["q"] is not None and v["q"] < 0.05 and v["n"] >= 100 and v["rate"] > 0.5)
        return out

    def tick(self, as_of: datetime, days_back=3):
        halted = bool(self.killswitch and self.killswitch.halted())
        if halted: self.n.send("integrity", "KILL SWITCH ACTIVE: no new predictions", "; ".join(self.killswitch.reasons()))
        made = [] if halted else self.scan(as_of, days_back); done = self.settle(as_of); st = self.standings()   # outcomes of earlier predictions are still recorded while halted
        for name, s in st.items():
            k1 = f"ph:{name}"
            if s["ph"]["alarm"] and not self._seen(k1): self.n.send("drift_alarm", f"{s['label']}: hit rate has dropped below its claimed level", f"n={s['n']}, rate={s['rate']:.1%}", rule=name, key=k1)
            k2 = f"flag:{name}"
            if s["flag"] and not self._seen(k2):
                extra = " This is a CONTROL rule: treat as a lead to pre-register, not a result." if s["tier"] != "promising" else ""
                self.n.send("evidence", f"{s['label']}: hit rate {s['rate']:.1%} is above 50% after correcting for the {s["group_size"]} rules in its group ({s["group"]})", f"n={s['n']}, q={s['q']:.3f}.{extra}", rule=name, key=k2)
        return made, done, st

    def _seen(self, key): return any(n.get("key") == key for n in self.n.recent(100000))
    def integrity(self): return self.store.verify_integrity() + self.scores.verify()
