"""The validation gauntlet: turns an event table into a pass/fail report with reasons and a RECOMMENDED registry status (never applied automatically)."""
import numpy as np, pandas as pd
from scipy.stats import norm
from .bootstrap import day_cluster_pvalue
from .multitest import expected_max_z

def evaluate_hypothesis(ev: pd.DataFrame, n_trials: int, oos_start, null=0.5, alpha=0.05, min_n=300, min_oos_n=100, min_year_share=0.6,
                        pbo=None, all_p=None, expectancy_ci=None, B=10000):
    """ev: columns day, hit (0/1 or numeric measure compared with `null`). n_trials: how many ideas were tried in the same search (multiple-testing burden).
    oos_start: first date of the out-of-sample period (events from then on are OOS). all_p: optional list of every trial's p-value (enables Holm)."""
    ev = ev.copy(); ev["day"] = pd.to_datetime(ev["day"]); ev["year"] = ev.day.dt.year; cut = pd.Timestamp(oos_start)
    ins, oos = ev[ev.day < cut], ev[ev.day >= cut]
    p_all = day_cluster_pvalue(ev.hit, ev.day, null, B); p_oos = day_cluster_pvalue(oos.hit, oos.day, null, B) if len(oos) else 1.0
    if all_p is not None:
        from .multitest import holm
        adj = float(holm(np.asarray(all_p, float))[int(np.argmin(np.abs(np.asarray(all_p) - p_all)))])
    else: adj = min(1.0, p_all * n_trials)
    yr = ev.groupby("year").hit.mean(); full = yr[ev.groupby("year").size() >= 30]; share = float((full > null).mean()) if len(full) else 0.0
    z_obs = float(norm.isf(max(p_all, 1e-12))); z_noise = expected_max_z(n_trials)
    g = [("enough events", len(ev) >= min_n, f"n={len(ev)} (need {min_n})"),
         ("out-of-sample data present", len(oos) >= min_oos_n, f"OOS n={len(oos)} (need {min_oos_n})"),
         ("beats null after multiple-testing correction", adj < alpha, f"adjusted p={adj:.4f} for {n_trials} trials (alpha {alpha})"),
         ("holds out of sample", len(oos) >= min_oos_n and oos.hit.mean() > null and p_oos < 0.10, f"OOS value {oos.hit.mean():.4f}, OOS p={p_oos:.3f}" if len(oos) else "no OOS"),
         ("consistent across years", share >= min_year_share, f"{share:.0%} of years above null (need {min_year_share:.0%})"),
         ("better than best-of-N noise", z_obs > z_noise, f"observed z={z_obs:.2f} vs typical best of {n_trials} noise tests z={z_noise:.2f}")]
    if pbo is not None: g.append(("low probability of backtest overfitting", pbo < 0.5, f"PBO={pbo:.2f} (need < 0.50)"))
    passed = all(x[1] for x in g)
    if len(ev) < min_n or len(oos) < min_oos_n: verdict = "INSUFFICIENT"
    else: verdict = "PASS" if passed else "FAIL"
    if verdict == "INSUFFICIENT": rec = "PROVISIONAL (shadow only)"
    elif verdict == "PASS": rec = "VALIDATED-eligible" if expectancy_ci and expectancy_ci[0] > 0 else "PROVISIONAL (direction evidence only; no after-cost expectancy yet)"
    else: rec = "REGIME_UNSTABLE" if (p_all < alpha and not dict((x[0], x[1]) for x in g)["consistent across years"] or p_all < alpha and len(oos) and oos.hit.mean() <= null + 0.005) else "RETIRED"
    return dict(verdict=verdict, recommended_status=rec, n=len(ev), oos_n=len(oos), value=float(ev.hit.mean()), in_sample=float(ins.hit.mean()) if len(ins) else None,
                oos=float(oos.hit.mean()) if len(oos) else None, p_unadjusted=p_all, p_adjusted=adj, p_oos=p_oos, year_share_above_null=share,
                by_year={int(k): round(float(v), 3) for k, v in yr.items()}, gates=[dict(gate=a, passed=bool(b), detail=c) for a, b, c in g])

def to_registry_evidence(rep, measure, pbo=None):
    return dict(sample_n=rep["n"], out_of_sample_n=rep["oos_n"], measure=measure, result=f"{rep['value']:.4f} overall, OOS {rep['oos']}", pbo=pbo,
                expectancy_after_costs={"value": None, "ci_95": None}, gauntlet_verdict=rep["verdict"], recommended_status=rep["recommended_status"])
