"""Exit 0 if the tracker should run now (market open, not a quiet spell), else exit 1. Used by the scheduler to save free-plan credits and to avoid false 'stale feed' halts while resting."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timezone
from forex_phase5.twelvedata_feed import active_now
ok = active_now(datetime.now(timezone.utc)); print("active" if ok else "resting (market closed or quiet spell)"); sys.exit(0 if ok else 1)
