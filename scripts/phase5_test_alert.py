"""Sends one test message to every configured alert channel and says which worked."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from forex_phase5.delivery import channels
chs = channels()
if not chs: print("No alert channel configured (set NTFY_TOPIC, or Telegram / Slack / SMTP secrets)."); sys.exit(0)
for name, send in chs:
    try: send("Test alert", "If you can read this, alerts from the forex shadow tracker reach you.", "default"); print(f"{name}: sent")
    except Exception as e: print(f"{name}: FAILED ({type(e).__name__})")
