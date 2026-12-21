"""Phase 6 - validation: stage ledger with evidence gates, White-style reality check, kill switch, honest alerts, overrides log, nightly review.
Nothing here trades. It decides which shadow rules may move toward 'observation-only live' and, much later, 'candidate'; only a human can promote."""
from .chainlog import ChainLog
from .gates import evaluate_rule, GATE_DEFAULTS
from .realitycheck import reality_check
from .stages import StageLedger, StageError
from .killswitch import KillSwitch
from .alerts import format_alert, AlertRefused
from .review import nightly_review
from .overrides import OverrideLog
