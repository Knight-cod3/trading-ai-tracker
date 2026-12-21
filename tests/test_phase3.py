import numpy as np, pandas as pd, pytest
from forex_phase3 import *
def test_holm_bonferroni_bh():
    p=np.array([0.01,0.04,0.03,0.005]); assert np.allclose(bonferroni(p),[0.04,0.16,0.12,0.02]); h=holm(p); assert np.allclose(h,[0.03,0.06,0.06,0.02]); assert (h<=bonferroni(p)+1e-12).all()
    q=bh_qvalues(p); assert (q<=h+1e-12).all() and q.min()>0
def test_expected_max_z():
    assert abs(expected_max_z(1))<1e-9; assert 1.4<expected_max_z(10)<1.8; assert expected_max_z(100)>expected_max_z(10)
def test_cluster_pvalue_null_vs_effect():
    rng=np.random.default_rng(1); day=np.repeat(np.arange(500),3)
    assert day_cluster_pvalue(rng.random(1500)<0.5,day,B=2000)>0.05
    assert day_cluster_pvalue(rng.random(1500)<0.60,day,B=2000)<0.01
def test_calibration_metrics_and_recalibration():
    rng=np.random.default_rng(2); p=rng.random(20000); y=(rng.random(20000)<p).astype(float)
    assert ece(p,y)<0.02; bd=brier_decomposition(p,y); assert bd["reliability"]<0.001 and abs(bd["brier"]-(bd["reliability"]-bd["resolution"]+bd["uncertainty"]))<2e-3
    over=np.clip(0.5+(p-0.5)*2.0,0.01,0.99); assert ece(over,y)>0.1
    f=fit_recalibrator(over[:10000],y[:10000],"isotonic"); assert ece(f(over[10000:]),y[10000:])<0.03
    g=fit_recalibrator(over[:10000],y[:10000],"platt"); assert ece(g(over[10000:]),y[10000:])<0.05
    with pytest.raises(ValueError): fit_recalibrator(p[:50],y[:50])
def test_walk_forward_no_leakage():
    d=pd.date_range("2020-01-01","2025-12-31",freq="D"); df=pd.DataFrame(dict(date=d,x=np.arange(len(d))))
    for name,tr,te in walk_forward_splits(df.date.values,min_train_periods=2,embargo_days=5):
        assert df.date.iloc[tr].max()+pd.Timedelta(days=5)<=df.date.iloc[te].min(); assert len(set(tr)&set(te))==0
    T,s=run_walk_forward(df,"date",lambda a,b:np.full(len(b),a.x.mean()),lambda b,pr:float((pr<b.x.mean()).mean()),min_train_periods=2); assert s["folds"]==4 and s["mean"]==1.0
def test_pbo_noise_vs_real():
    rng=np.random.default_rng(3); noise=rng.normal(0,1,(64,20)); assert 0.3<pbo_cscv(noise)["pbo"]<0.7
    real=rng.normal(0,1,(64,20)); real[:,7]+=1.5; assert pbo_cscv(real)["pbo"]<0.1
def _ev(rate,years=(2020,2021,2022,2023,2024,2025),n=800,seed=0):
    rng=np.random.default_rng(seed); days=[];hit=[]
    for y in years:
        d=pd.date_range(f"{y}-01-01",f"{y}-12-31"); k=max(1,round(n/len(years)/len(d))); d=d.repeat(k)
        days+=list(d); hit+=list((rng.random(len(d))<(rate if np.isscalar(rate) else rate[y])).astype(int))
    return pd.DataFrame(dict(day=days,hit=hit))
def test_gauntlet_real_effect_passes_but_not_validated_without_expectancy():
    r=evaluate_hypothesis(_ev(0.58,n=3000),n_trials=10,oos_start="2024-01-01",pbo=0.2); assert r["verdict"]=="PASS" and r["recommended_status"].startswith("PROVISIONAL")
    r2=evaluate_hypothesis(_ev(0.58,n=3000),n_trials=10,oos_start="2024-01-01",expectancy_ci=[0.01,0.1]); assert r2["recommended_status"]=="VALIDATED-eligible"
def test_gauntlet_noise_fails_and_multiple_testing_bites():
    r=evaluate_hypothesis(_ev(0.5,n=3000,seed=5),n_trials=10,oos_start="2024-01-01"); assert r["verdict"]=="FAIL" and r["recommended_status"]=="RETIRED"
    weak=_ev(0.535,n=3000,seed=7); a=evaluate_hypothesis(weak,n_trials=1,oos_start="2024-01-01"); b=evaluate_hypothesis(weak,n_trials=200,oos_start="2024-01-01"); assert b["p_adjusted"]>a["p_adjusted"]
def test_gauntlet_decay_flagged_regime_unstable():
    rate={2020:.60,2021:.60,2022:.60,2023:.60,2024:.49,2025:.49}; r=evaluate_hypothesis(_ev(rate,n=6000,seed=2),n_trials=3,oos_start="2024-01-01"); assert r["verdict"]=="FAIL" and r["recommended_status"]=="REGIME_UNSTABLE"
def test_gauntlet_insufficient():
    assert evaluate_hypothesis(_ev(0.6,years=(2025,),n=365),n_trials=1,oos_start="2025-01-20",min_n=1000)["verdict"]=="INSUFFICIENT"
