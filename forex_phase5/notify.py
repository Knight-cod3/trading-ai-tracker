"""Notifications. The system cannot send email/phone messages from this environment, so the default sinks are an append-only log file and the console.
Add a sink (any callable taking one dict) to forward to email/Telegram/Slack on a machine that has the access. Notifications are information, never trade orders."""
from __future__ import annotations
import json, sys
from datetime import datetime, timezone
KINDS = ("signal", "outcome", "drift_alarm", "evidence", "feed_stale", "integrity", "info")

class Notifier:
    def __init__(self, log_path="phase5_notifications.jsonl", sinks=None, console=True, clock=None):
        self.log_path, self.sinks, self.console = log_path, list(sinks or []), console; self.clock = clock or (lambda: datetime.now(timezone.utc))
    def send(self, kind, title, body="", **data):
        if kind not in KINDS: raise ValueError(kind)
        n = dict(at_utc=self.clock().isoformat().replace("+00:00", "Z"), kind=kind, title=title, body=body, **data)
        with open(self.log_path, "a") as f: f.write(json.dumps(n, default=str) + "\n")
        if self.console: print(f"[{kind}] {title} {body}".strip(), file=sys.stdout)
        for s in self.sinks:
            try: s(n)
            except Exception as e: print(f"[notify sink failed] {e}", file=sys.stderr)
        return n
    def recent(self, k=20):
        try: lines = open(self.log_path).read().splitlines()[-k:]
        except FileNotFoundError: return []
        return [json.loads(x) for x in lines][::-1]
