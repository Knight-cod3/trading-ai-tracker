import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timezone, timedelta
from forex_phase5.delivery import channels, Pusher
class Rec:
    def __init__(self): self.calls = []
    def __call__(self, url, data=None, headers=None, json_body=None, timeout=15): self.calls.append((url, data, headers, json_body))
ENV = {"NTFY_TOPIC": "secret-topic-123", "SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/AAA/BBB/CCC", "TELEGRAM_BOT_TOKEN": "123:ABCDEF", "TELEGRAM_CHAT_ID": "42"}
def test_channels_only_when_configured():
    assert channels({}) == [] and [n for n, _ in channels(ENV, Rec())] == ["ntfy", "telegram", "slack"]
def test_push_dedupes_and_filters(tmp_path):
    r = Rec(); t = [datetime(2026, 12, 24, 12, tzinfo=timezone.utc)]; p = Pusher(str(tmp_path / "s.json"), env=ENV, post=r, clock=lambda: t[0])
    assert p.push("integrity", "KILL SWITCH", "stale") == ["ntfy", "telegram", "slack"] and len(r.calls) == 3
    assert p.push("integrity", "KILL SWITCH", "stale") == [] and len(r.calls) == 3                 # repeat suppressed
    t[0] += timedelta(hours=7); assert p.push("integrity", "KILL SWITCH", "stale")                  # after 6 h it may repeat
    assert p.push("signal", "x", "y", tier="control") == []                                        # controls not pushed by default
    assert p.push("signal", "x", "y", key="a", tier="promising")
    assert "Observation only" in str(r.calls[0][1])
def test_state_persists_and_failures_never_raise(tmp_path):
    def bad(*a, **k): raise RuntimeError("boom secret-topic-123")
    p = Pusher(str(tmp_path / "s.json"), env=ENV, post=bad); assert p.push("evidence", "t", "b") == []      # no raise
    p2 = Pusher(str(tmp_path / "s.json"), env=ENV, post=Rec()); p2.push("evidence", "t", "b", key="k")
    assert json.load(open(tmp_path / "s.json"))
def test_refusals_collapse_to_one_message(tmp_path):
    r = Rec(); p = Pusher(str(tmp_path / "s.json"), env={"NTFY_TOPIC": "abcdefgh"}, post=r)
    for i in range(5): p.sink(dict(kind="integrity", title=f"prediction refused LIVE-x-{i}", body="unknown hypothesis version"))
    assert len(r.calls) == 1
