"""Delivery of tracker notifications to your phone or inbox. Observation only: messages say what the shadow tracker saw, never what to trade.
Channels switch on when their environment variables exist (set them as secrets, never in files):
  ntfy (phone push, no account):  NTFY_TOPIC  [NTFY_SERVER, default https://ntfy.sh]   -- choose a long random topic name; anyone who knows it can read it
  Telegram:                       TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  Slack:                          SLACK_WEBHOOK_URL
  Email (SMTP):                   SMTP_HOST, SMTP_USER, SMTP_PASS, ALERT_EMAIL_TO  [SMTP_PORT default 465]
Which messages are pushed: evidence flags, drift alarms, kill switch / integrity, feed problems, a once-a-day heartbeat, and (ALERT_SIGNALS=promising|all|none, default promising) new signals.
Repeats are suppressed (the same problem is not re-sent for 6 hours; drift alarms 24 hours), so a long outage is one message, not hundreds. Sending can never break the tracker."""
from __future__ import annotations
import json, os, smtplib, ssl, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
PUSH_KINDS = {"evidence": 0, "drift_alarm": 24, "integrity": 6, "feed_stale": 6, "heartbeat": 20, "signal": 0}
PRIORITY = {"integrity": "high", "feed_stale": "high", "drift_alarm": "high", "evidence": "default", "heartbeat": "low", "signal": "default"}
def _post(url, data=None, headers=None, json_body=None, timeout=15):
    if json_body is not None: data = json.dumps(json_body).encode(); headers = {**(headers or {}), "Content-Type": "application/json"}
    elif isinstance(data, str): data = data.encode()
    elif isinstance(data, dict): data = urllib.parse.urlencode(data).encode()
    urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}, method="POST"), timeout=timeout).read()
def channels(env=None, post=_post):
    """-> list of (name, send(title, text, priority)) for every configured channel."""
    e = env if env is not None else os.environ; out = []
    if e.get("NTFY_TOPIC"):
        url = f"{e.get('NTFY_SERVER', 'https://ntfy.sh').rstrip('/')}/{e['NTFY_TOPIC']}"
        out.append(("ntfy", lambda t, x, p: post(url, data=x, headers={"Title": t.encode("ascii", "replace").decode(), "Priority": p})))
    if e.get("TELEGRAM_BOT_TOKEN") and e.get("TELEGRAM_CHAT_ID"):
        url = f"https://api.telegram.org/bot{e['TELEGRAM_BOT_TOKEN']}/sendMessage"
        out.append(("telegram", lambda t, x, p: post(url, data={"chat_id": e["TELEGRAM_CHAT_ID"], "text": f"{t}\n\n{x}"[:4000]})))
    if e.get("SLACK_WEBHOOK_URL"):
        out.append(("slack", lambda t, x, p: post(e["SLACK_WEBHOOK_URL"], json_body={"text": f"*{t}*\n{x}"})))
    if e.get("SMTP_HOST") and e.get("SMTP_USER") and e.get("SMTP_PASS") and e.get("ALERT_EMAIL_TO"):
        def mail(t, x, p):
            m = EmailMessage(); m["Subject"] = f"[Forex tracker] {t}"; m["From"] = e["SMTP_USER"]; m["To"] = e["ALERT_EMAIL_TO"]; m.set_content(x)
            with smtplib.SMTP_SSL(e["SMTP_HOST"], int(e.get("SMTP_PORT", 465)), context=ssl.create_default_context(), timeout=20) as s: s.login(e["SMTP_USER"], e["SMTP_PASS"]); s.send_message(m)
        out.append(("email", mail))
    return out
class Pusher:
    def __init__(self, state_path, env=None, post=_post, clock=None):
        self.env = env if env is not None else os.environ; self.chs = channels(self.env, post); self.path = state_path; self.clock = clock or (lambda: datetime.now(timezone.utc))
        try: self.state = json.load(open(state_path))
        except Exception: self.state = {}
        self.signals = self.env.get("ALERT_SIGNALS", "promising").lower()
    @property
    def enabled(self): return bool(self.chs)
    def _secrets(self): return [v for k, v in self.env.items() if v and any(s in k for s in ("TOKEN", "PASS", "WEBHOOK", "TOPIC")) and len(v) > 6]
    def push(self, kind, title, text, key=None, tier=None):
        """Send one message to every channel unless it is a repeat or filtered out. Returns the channel names used."""
        if kind not in PUSH_KINDS or not self.chs: return []
        if kind == "signal" and (self.signals == "none" or (self.signals == "promising" and tier != "promising")): return []
        now = self.clock(); k = f"{kind}:{key or title}"; hrs = PUSH_KINDS[kind]; last = self.state.get(k)
        if hrs and last and now - datetime.fromisoformat(last) < timedelta(hours=hrs): return []
        used = []
        for name, send in self.chs:
            try: send(title, text + "\n\nObservation only. Not financial advice, not a trade recommendation.", PRIORITY[kind]); used.append(name)
            except Exception as ex:
                msg = str(ex)
                for s in self._secrets(): msg = msg.replace(s, "***")
                print(f"[alert delivery failed: {name}] {msg[:150]}")
        if used:
            self.state[k] = now.isoformat(); self.state = {a: b for a, b in self.state.items() if now - datetime.fromisoformat(b) < timedelta(days=3)}
            try: json.dump(self.state, open(self.path, "w"))
            except Exception: pass
        return used
    def sink(self, n):
        """Notifier sink: forwards the relevant kinds of tracker notifications. (Signals are pushed separately, with the full alert text.)"""
        if n["kind"] in ("evidence", "drift_alarm", "integrity", "feed_stale"):
            t = n["title"]; key = "prediction refused" if t.startswith("prediction refused") else "cannot score" if t.startswith("cannot score") else t   # one message per problem type, not per event
            self.push(n["kind"], t, n.get("body", "") or t, key=key)
