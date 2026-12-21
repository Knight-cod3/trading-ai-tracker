"""Static, self-contained HTML dashboard (no external files, no network). Read-only view of the ledgers."""
from __future__ import annotations
import html, json
from datetime import datetime
from .monitors import required_n
def _pct(x): return "–" if x is None else f"{x*100:.1f}%"
def _e(x): return html.escape(str(x))

CSS = """:root{--bg:#fafaf8;--fg:#1d1d1b;--mut:#6b6b66;--card:#fff;--line:#e3e2dc;--ok:#1a7f4b;--warn:#b26a00;--bad:#b3261e}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#161615;--fg:#ececea;--mut:#9b9b95;--card:#1f1f1d;--line:#34342f;--ok:#4cc38a;--warn:#e0a03a;--bad:#f2766d}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}main{max-width:980px;margin:0 auto;padding:24px 16px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:28px 0 8px}.mut{color:var(--mut)}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:8px 0;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}th{color:var(--mut);font-weight:600}
.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}.note{font-size:13px;color:var(--mut)}"""

TIERS = [("promising", "Promising (passed a pre-registered test)", "Claimed hit rates are shrunk below what the test showed."),
         ("unstable", "Unstable (passed, then faded)", "Tracked to see whether the fade continues."),
         ("control", "Controls (failed their test; no edge claimed)", "These should sit near 50%. A control that looks good after the correction is a lead to pre-register, not a result.")]

def render_dashboard(runner, feed_status, as_of: datetime, is_replay=False, history_events_per_year=None, path="phase5_dashboard.html", calendar_end=None):
    st = runner.standings(); rows = runner.scores.rows(); integ = runner.integrity(); notes = runner.n.recent(12); nr = len(st)
    h = []; a = h.append
    a(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Forex shadow tracker</title><style>{CSS}</style><main>")
    a(f"<h1>Forex shadow tracker</h1><div class=mut>As of {_e(as_of.strftime('%Y-%m-%d %H:%M UTC'))} · advisory only, nothing here places trades · {nr} rules tracked</div>")
    if is_replay: a("<div class='card warn'><b>REPLAY MODE.</b> This view replays history that earlier tests already used. It checks the plumbing and is not evidence.</div>")
    if calendar_end is not None:
        late = calendar_end < as_of
        a(f"<div class='card {'warn' if late else ''}'>News calendar covers events up to {_e(calendar_end.strftime('%Y-%m-%d'))}. {'<b>Calendar is out of date: the M15 models and the trend-pullback rule are paused until it is extended.</b>' if late else 'OK.'}</div>")
    a("<h2>Feed</h2><div class=card><table><tr><th>Pair<th>Last bar (UTC)<th>Lag (min)<th>Market<th>Status</tr>")
    for f in feed_status: a(f"<tr><td>{_e(f['pair'])}<td>{_e(f['last_bar_utc'])}<td>{_e(f['lag_min'])}<td>{'open' if f['market_open'] else 'closed'}<td class={'bad' if f['stale'] else 'ok'}>{'STALE' if f['stale'] else 'ok'}</tr>")
    a("</table></div>")
    a(f"<div class='note'>Early-evidence flag = hit rate above 50% with a Benjamini-Hochberg q-value below 0.05 across all {nr} rules, at least 100 scored events. Mean pips are per trade at executable bid/ask with zero markup (net) and at mid prices (gross).</div>")
    for tier, title, note in TIERS:
        items = [(k, v) for k, v in st.items() if v["tier"] == tier]
        if not items: continue
        a(f"<h2>{_e(title)}</h2><div class=mut>{_e(note)}</div><div class=card><table><tr><th>Rule<th>Family<th>Events<th>Hit rate<th>95% range<th>Claimed<th>q-value<th>Gross pips<th>Net pips<th>Status</tr>")
        for k, v in items:
            ci = "–" if not v["n"] else f"{_pct(v['ci'][0])} to {_pct(v['ci'][1])}"
            stat = ("bad", "DRIFT ALARM") if v["ph"]["alarm"] else ("ok", "EARLY EVIDENCE") if v["flag"] else ("mut", "collecting")
            qtxt = '–' if v['q'] is None else '%.3f' % v['q']
            fm = lambda x: "–" if x is None else f"{x:+.2f}"
            a(f"<tr><td>{_e(v['label'])}<td>{_e(v['family'])}<td>{v['n']}<td>{_pct(v['rate'])}<td>{ci}<td>{_pct(v['claimed'])}<td>{qtxt}<td>{fm(v['mean_gross'])}<td>{fm(v['mean_net'])}<td class={stat[0]}>{stat[1]}</tr>")
        a("</table></div>")
    a("<h2>Recent scored signals</h2><div class=card><table><tr><th>Decision (UTC)<th>Rule<th>Pair<th>Call<th>Moved (pips)<th>Result<th>Official</tr>")
    for r in rows[-12:][::-1]: a(f"<tr><td>{_e(r['decision_utc'])}<td>{_e(r['rule'])}<td>{_e(r['pair'])}<td>{_e(r['direction'])}<td>{_e(r['fw_pips'])}<td>{'hit' if r['hit']==1 else 'miss' if r['hit']==0 else 'no scored move'}<td>{'yes' if r['official'] else 'no'}</tr>")
    if not rows: a("<tr><td colspan=7 class=mut>No scored signals yet.</tr>")
    a("</table></div><h2>Latest notifications</h2><div class=card><table>")
    for n in notes: a(f"<tr><td class=mut>{_e(n['at_utc'])}<td>{_e(n['kind'])}<td>{_e(n['title'])} {_e(n.get('body',''))}</tr>")
    if not notes: a("<tr><td class=mut>None yet.</tr>")
    a(f"</table></div><h2>Integrity</h2><div class=card>{'<span class=ok>Ledgers verified: no tampering detected.</span>' if not integ else '<span class=bad>PROBLEMS: ' + _e('; '.join(integ)) + '</span>'}"
      f"<div class=note>Prediction ledger head {_e(runner.store.head_hash('predictions')[:16])}… · scorebook head {_e(runner.scores.head()[:16])}… (copy these somewhere outside the files to make tampering detectable later)</div></div></main>")
    open(path, "w").write("".join(h)); return path
