"""Phase 3 - statistical intelligence: multiple-testing control, cluster bootstrap, calibration, walk-forward, PBO, and the validation gauntlet."""
from .multitest import holm, bonferroni, bh_qvalues, expected_max_z
from .bootstrap import day_cluster_pvalue
from .calibration import reliability_table, brier_decomposition, ece, fit_recalibrator
from .walkforward import walk_forward_splits, run_walk_forward
from .pbo import pbo_cscv
from .gauntlet import evaluate_hypothesis
