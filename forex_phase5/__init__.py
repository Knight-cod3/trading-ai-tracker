"""Phase 5 - live shadow tracking: feed adapter, signal rules, shadow runner, drift/sequential monitors, notifications, dashboard.
Advisory only. Never places trades. Predictions go to the Phase 2 ledger as shadow entries (acted_on=false)."""
from .feed import BarsView, LookAheadError, load_live, feed_status
from .signals import RULES, fix_reversal_signal, reversal_1500_signal
from .library import LIB, detect_all, score_signal
from .runner import ShadowRunner
from .monitors import page_hinkley, sprt, wilson, required_n
from .notify import Notifier
from .dashboard import render_dashboard

from .status import build_status, render_text, render_html
