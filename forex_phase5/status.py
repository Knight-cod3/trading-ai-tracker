"""Plain-English status report ("weather report") for the shadow tracker: what it is doing, processing and waiting for. Read-only."""
from __future__ import annotations
import contextlib, html, json, os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from .monitors import required_n
NY = ZoneInfo("America/New_York")
WINDOWS = [("Asian", 20, 24), ("London", 2, 5), ("New York open", 7, 9), ("London close / mid-morning", 10, 12)]
def _fmt(td):
    m = int(td.total_seconds() // 60); h, mm = divmod(max(m, 0), 60); d, h = divmod(h, 24)
    return (f"{d}d " if d else "") + (f"{h}h " if h or d else "") + f"{mm}m"
def window_now(as_of):
    t = as_of.astimezone(NY)
    for name, a, b in WINDOWS:
        if a <= t.hour < b: return name, t.replace(hour=b % 24, minute=0, second=0, microsecond=0) + (timedelta(days=1) if b == 24 else timedelta())
    return None, None
def next_window(as_of):
    t = as_of.astimezone(NY); best = None
    for d in range(0, 4):
        for name, a, b in WINDOWS:
            s = (t + timedelta(days=d)).replace(hour=a, minute=0, second=0, microsecond=0)
            if s > t and (best is None or s < best[1]): best = (name, s)
    return best
def build_status(runner, feed_status, as_of, EV=None, killswitch=None, search_log=None, calendar_end=None):
    as_of = as_of.astimezone(timezone.utc); ny = as_of.astimezone(NY); lines = []; needs = []
    stale = [f for f in feed_status if f["stale"]]; open_ = any(f["market_open"] for f in feed_status); halted = bool(killswitch and killswitch.halted())
    win, win_end = window_now(as_of); nxt = next_window(as_of)
    # headline
    if halted: head = ("HALTED", "bad", "Kill switch is on: no new predictions are being made. Finished ones are still scored.")
    elif stale: head = ("BLIND", "bad", "Price feed is behind (" + ", ".join(f"{f['pair']} {f['lag_min']} min" for f in stale) + "). Not trusting any new signals until it catches up.")
    elif not open_: head = ("QUIET", "mut", "Market is closed. Nothing to watch until it reopens.")
    elif win: head = ("WATCHING", "ok", f"{win} window is open for another {_fmt(win_end - ny)}. All rules are being scanned.")
    else: head = ("WAITING", "mut", f"Between windows. Next: {nxt[0]} window in {_fmt(nxt[1] - ny)} ({nxt[1].strftime('%a %H:%M')} New York time).")
    # feed
    for f in feed_status:
        if f["lag_min"] is not None and f["lag_min"] < 0: f["lag_min"] = 0.0
    feed = [f"{f['pair']}: last bar {f['last_bar_utc'] or 'none'} UTC, {('%.0f min behind' % f['lag_min']) if f['lag_min'] else ('up to date' if f['lag_min'] == 0 else 'no data')}, market {'open' if f['market_open'] else 'closed'}" for f in feed_status]
    # pending
    pend = []
    with contextlib.closing(runner.store.connect()) as db:
        rows = db.execute("SELECT p.content_json FROM predictions p LEFT JOIN outcomes o ON o.prediction_id=p.prediction_id WHERE o.prediction_id IS NULL").fetchall()
    for r in rows:
        p = json.loads(r["content_json"]); ts = datetime.fromisoformat(p["timestamp_utc"].replace("Z", "+00:00")); due = ts + timedelta(minutes=p["horizon_minutes"] + 1)
        pend.append((due, p["rule"], p["instrument"], p["direction"], due - as_of))
    pend.sort()
    # scores
    sc = runner.scores.rows(); today = [x for x in sc if x["decision_utc"][:10] == as_of.strftime("%Y-%m-%d")]
    st = runner.standings(); prom = {k: v for k, v in st.items() if v["tier"] == "promising"}
    prog = [f"{v['label']}: {v['n']} events so far; about {required_n(v['claimed']+0.01)} needed for a clean read of its claimed {v['claimed']*100:.0f}% (hit rate so far {('%.1f%%' % (v['rate']*100)) if v['rate'] is not None else 'none yet'})" for v in prom.values()]
    # calendar
    news = None
    if EV is not None:
        cur = int(as_of.timestamp() // 60); fut = EV[EV >= cur]
        if len(fut): news = datetime.fromtimestamp(int(fut[0]) * 60, tz=timezone.utc)
    # discovery
    disc = None
    if search_log and os.path.exists(search_log):
        last = [json.loads(l) for l in open(search_log) if l.strip()][-1]; disc = f"last scan {last['at_utc'][:16].replace('T',' ')} UTC ({last['mode']}), {last['leads']} lead(s), {last['strong']} strong"
    # needs you
    if halted: needs.append("Kill switch is on. Find out why (see the notifications), then resume it yourself.")
    if stale and open_: needs.append("Feed is stale during market hours. If it stays like this, the downloader may be blocked or throttled; tell Claude.")
    if calendar_end is not None and (calendar_end - as_of).days < 60: needs.append(f"News calendar ends {calendar_end.strftime('%Y-%m-%d')}. Extend it soon.")
    for k, v in st.items():
        if v["flag"]: needs.append(f"{v['label']} shows early evidence (above 50% after correction). Review it; it is a lead, not a result.")
        if v["ph"]["alarm"]: needs.append(f"{v['label']} drift alarm: hit rate fell below its claim.")
    integ = runner.integrity()
    if integ: needs.append("Ledger integrity problem: " + "; ".join(integ))
    return dict(as_of=as_of, ny=ny, head=head, feed=feed, window=win, next_window=nxt, pending=pend, scored_total=len(sc), scored_today=len(today),
                hits_today=sum(1 for x in today if x["hit"] == 1), progress=prog, news=news, discovery=disc, needs=needs, n_rules=len(st), integrity_ok=not integ)
def render_text(s):
    L = [f"STATUS: {s['head'][0]}", s["head"][2], "", f"Now: {s['ny'].strftime('%a %Y-%m-%d %H:%M')} New York ({s['as_of'].strftime('%H:%M')} UTC)", "", "Feed"] + ["  " + x for x in s["feed"]]
    L += ["", f"Watching: {s['n_rules']} rules on EURUSD, GBPUSD, USDJPY, scanned every tick."]
    L += ["", "Waiting on (made a call, outcome not in yet)"] + (["  " + f"{r} {pair}: called {d}, result due in {_fmt(w)}" if w.total_seconds() > 0 else "  " + f"{r} {pair}: called {d}, scoring on next tick" for _, r, pair, d, w in s["pending"][:10]] or ["  nothing pending"])
    L += ["", f"Scored so far: {s['scored_total']} events ({s['scored_today']} today, {s['hits_today']} hits today)", "", "Progress toward evidence"] + ["  " + x for x in s["progress"]]
    L += ["", "Next scheduled news: " + (f"{s['news'].strftime('%a %Y-%m-%d %H:%M')} UTC (in {_fmt(s['news'] - s['as_of'])})" if s["news"] else "none in calendar")]
    if s["discovery"]: L += ["Discovery lane: " + s["discovery"]]
    L += ["Ledger integrity: " + ("verified" if s["integrity_ok"] else "PROBLEM"), "", "Needs you: " + ("nothing right now." if not s["needs"] else "")] + ["  - " + x for x in s["needs"]]
    return "\n".join(L)
def render_html(s):
    e = html.escape; cls = s["head"][1]
    col = {"ok": "#1a7f4b", "bad": "#b3261e", "mut": "#6b6b66"}[cls]
    li = lambda xs: "".join(f"<li>{e(x)}</li>" for x in xs) or "<li>nothing</li>"
    pend = [f"{r} {p}: called {d}, " + (f"result due in {_fmt(w)}" if w.total_seconds() > 0 else "scoring on next tick") for _, r, p, d, w in s["pending"][:10]]
    nw = e(s['news'].strftime('%a %Y-%m-%d %H:%M') + ' UTC (in ' + _fmt(s['news'] - s['as_of']) + ')') if s['news'] else 'none in calendar'
    return (f"<div class=card style='border-left:6px solid {col}'><h2 style='margin:0;color:{col}'>{e(s['head'][0])}</h2><p>{e(s['head'][2])}</p>"
            f"<p class=mut>Now {e(s['ny'].strftime('%a %H:%M'))} New York · {e(s['as_of'].strftime('%H:%M'))} UTC</p>"
            f"<h3>Feed</h3><ul>{li(s['feed'])}</ul><h3>Waiting on</h3><ul>{li(pend)}</ul>"
            f"<h3>Scored</h3><p>{s['scored_total']} events so far ({s['scored_today']} today, {s['hits_today']} hits today)</p>"
            f"<h3>Progress toward evidence</h3><ul>{li(s['progress'])}</ul>"
            f"<h3>Next news</h3><p>{nw}</p>"
            + (f"<h3>Discovery lane</h3><p>{e(s['discovery'])}</p>" if s["discovery"] else "") +
            f"<h3>Needs you</h3><ul>{li(s['needs']) if s['needs'] else '<li>nothing right now</li>'}</ul></div>")
