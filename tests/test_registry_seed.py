import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def test_registry_db_ships_with_the_hypotheses_the_promising_rules_need():
    """Without this file the two promising rules' predictions are refused ('unknown hypothesis version') and silently never tracked."""
    from forex_phase2 import ResearchStore
    s = ResearchStore(os.path.join(R, "forex_phase2.db"))
    assert s.get_hypothesis("H-002", 2) is not None and s.get_hypothesis("H-014", 1) is not None
    assert "!forex_phase2.db" in open(os.path.join(R, ".gitignore")).read()
