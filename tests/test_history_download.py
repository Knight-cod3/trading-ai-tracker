import sys, os, gzip
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import date
from scripts.history_download_dukascopy import days_of_year, run
def test_no_saturdays_and_resume(tmp_path):
    ds = list(days_of_year(2019, today=date(2019, 12, 31))); assert len(ds) == 313 and all(d.weekday() != 5 for d in ds)
    calls = []
    def fetch(pair, d):
        calls.append(d.date()); 
        if d.day == 3 and d.month == 1: raise RuntimeError("503")
        return [[d.strftime("%Y-%m-%d") + " 00:00"] + ["1.1"] * 8]
    a, f = run("EURUSD", 2018, str(tmp_path), fetch=fetch, pace=0); assert len(f) == 1 and "2018-01-03" in f[0]
    n1 = len(calls); a2, f2 = run("EURUSD", 2018, str(tmp_path), fetch=lambda p, d: [[d.strftime("%Y-%m-%d") + " 00:00"] + ["1.1"] * 8], pace=0)
    assert a2 == 1 and f2 == []                                      # only the failed day is retried
    rows = gzip.open(tmp_path / "eurusd_2018.csv.gz", "rt").read().splitlines(); assert len(rows) == 1 + 313
