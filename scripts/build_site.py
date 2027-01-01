"""Builds the static website into site/ : live dashboard, research results, validation report. Read-only; never trades."""
import os, sys, csv, html, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT=os.path.join(ROOT,"site"); os.makedirs(OUT,exist_ok=True)
CSS="body{font:15px/1.5 system-ui,sans-serif;max-width:980px;margin:0 auto;padding:16px;background:#fff;color:#111}@media(prefers-color-scheme:dark){body{background:#111;color:#eee}a{color:#8ab4f8}th{background:#222}}nav a{margin-right:14px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #8885;padding:4px 6px;text-align:left;vertical-align:top}th{background:#eee}.w{overflow-x:auto}pre{white-space:pre-wrap}.n{padding:8px;border:1px solid #c80;border-radius:6px;margin:10px 0}"
NAV='<nav><a href="index.html">Live dashboard</a><a href="status.html">Status</a><a href="research.html">Research results</a><a href="validation.html">Validation report</a></nav>'
NOTE='<div class="n">Research and observation only. Not financial advice, not trade recommendations. Nothing here executes trades.</div>'
def page(title,body): return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{CSS}</style></head><body>{NAV}<h1>{title}</h1>{NOTE}{body}</body></html>'
def w(n,s): open(os.path.join(OUT,n),"w",encoding="utf-8").write(s)
sp=os.path.join(ROOT,"phase5_status.html")
status_html=open(sp,encoding="utf-8").read() if os.path.exists(sp) else "<p>No status yet. The tracker has not run.</p>"
w("status.html",page("Status report",status_html))
from datetime import datetime, timezone
from forex_phase5.twelvedata_feed import active_now
if not active_now(datetime.now(timezone.utc)):
    status_html='<div class=card style="border-left:6px solid #6b6b66"><h2 style="margin:0">RESTING</h2><p>Market closed or a quiet spell (New York 12:30-14:30, 16:45-19:30). The tracker is deliberately not fetching or predicting now, to save free-plan data credits. The report below is from its last active run.</p></div>'+status_html
# live dashboard: reuse the tracker's own HTML if present
d=os.path.join(ROOT,"phase5_dashboard.html")
if os.path.exists(d):
    s=open(d,encoding="utf-8").read(); i=s.find("<body")
    inner=s[s.find(">",i)+1:s.rfind("</body>")] if i>=0 else s
    ap_=os.path.join(ROOT,"audit_summary.md"); audit_html=f"<div class=card><h2 style='margin:0'>Clock check (audit)</h2><pre style='white-space:pre-wrap'>{html.escape(open(ap_,encoding='utf-8').read())}</pre></div>" if os.path.exists(ap_) else ""
    w("index.html",page("Live shadow tracking",status_html+inner+audit_html))
else: w("index.html",page("Live shadow tracking","<p>No live data yet. The tracker has not run.</p>"))
# research ledger
rows=list(csv.reader(open(os.path.join(ROOT,"results","experiment_ledger.csv"),encoding="utf-8")))
t="<div class='w'><table><tr>"+"".join(f"<th>{html.escape(c)}</th>" for c in rows[0])+"</tr>"+"".join("<tr>"+"".join(f"<td>{html.escape(c)}</td>" for c in r)+"</tr>" for r in rows[1:])+"</table></div>"
w("research.html",page("Research results",f"<p>Every pre-registered test run so far, one row each. Conclusion so far: no direction signal survives costs; move size is forecastable; the fix and 15:00 reversals are weak and fading.</p>{t}"))
# validation report
v=os.path.join(ROOT,"phase6_validation_report.md")
if not os.path.exists(v): v=os.path.join(ROOT,"results","phase6_validation_report_EXAMPLE_empty.md")
w("validation.html",page("Validation report",f"<pre>{html.escape(open(v,encoding='utf-8').read())}</pre>"))
print("site built:",OUT)
