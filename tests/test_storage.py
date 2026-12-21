import sqlite3
from datetime import datetime, timezone, timedelta
import pytest
from forex_phase1.core import *
from forex_phase1.storage import Phase1Store, ConflictError

UTC = timezone.utc
T0 = datetime(2026, 1, 5, 13, 0, tzinfo=UTC)
EUR = Instrument("EURUSD", "EUR", "USD", .0001, 5)
CLOCK = lambda: datetime(2026, 1, 6, tzinfo=UTC)

def mk(tmp_path): return Phase1Store(tmp_path / "t.db", clock=CLOCK)
def S(i="s1", **kw):
    d = dict(snapshot_id=i, observed_at=T0, received_at=T0, instrument="EURUSD", session="LONDON_OPEN", bid=1.1, ask=1.1001, source="t")
    d.update(kw); return MarketSnapshot(**d)

def test_roundtrip_and_idempotent(tmp_path):
    st = mk(tmp_path)
    assert st.save_instrument(EUR) == "inserted" and st.save_instrument(EUR) == "unchanged"
    assert st.save_snapshot(S()) == "inserted" and st.save_snapshot(S()) == "unchanged"
    assert st.count_snapshots("eurusd") == 1 and st.count_snapshots() == 1

def test_conflicting_instrument_not_silently_ignored(tmp_path):   # regression: INSERT OR IGNORE
    st = mk(tmp_path); st.save_instrument(EUR)
    with pytest.raises(ConflictError):
        st.save_instrument(Instrument("EURUSD", "EUR", "USD", .0001, 5, contract_size=1000))
    st.save_instrument(Instrument("EURUSD", "EUR", "USD", .0001, 5, contract_size=1000, version=2))  # new version OK

def test_cost_model_not_overwritable(tmp_path):                  # regression: INSERT OR REPLACE
    st = mk(tmp_path); st.save_instrument(EUR)
    st.save_cost_model(CostModel("m1", "EURUSD", 1.0, effective_from=T0))
    with pytest.raises(ConflictError):
        st.save_cost_model(CostModel("m1", "EURUSD", 3.0, effective_from=T0))
    assert st.save_cost_model(CostModel("m1", "EURUSD", 3.0, effective_from=T0 + timedelta(days=30), version=2)) == "inserted"

def test_cost_model_needs_known_instrument(tmp_path):
    with pytest.raises(ValueError): mk(tmp_path).save_cost_model(CostModel("m", "EURUSD", 1.0, effective_from=T0))

def test_point_in_time_cost_lookup(tmp_path):
    st = mk(tmp_path); st.save_instrument(EUR)
    st.save_cost_model(CostModel("m1", "EURUSD", 1.0, effective_from=T0))
    st.save_cost_model(CostModel("m1", "EURUSD", 2.0, effective_from=T0 + timedelta(days=30), version=2))
    assert st.latest_cost_model("EURUSD", T0 + timedelta(days=1))["spread_pips"] == 1.0
    assert st.latest_cost_model("EURUSD", T0 + timedelta(days=31))["spread_pips"] == 2.0
    assert st.latest_cost_model("EURUSD", T0 - timedelta(days=1)) is None

def test_update_and_delete_blocked(tmp_path):                     # regression: rows were mutable
    st = mk(tmp_path); st.save_snapshot(S())
    with st.connect() as db:
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            db.execute("UPDATE market_snapshots SET bid=9.9")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            db.execute("DELETE FROM market_snapshots")
    assert st.count_snapshots() == 1

def test_integrity_check_detects_tampering(tmp_path):
    st = mk(tmp_path); st.save_snapshot(S()); assert st.verify_integrity() == []
    with st.connect() as db:                                      # attacker drops trigger then edits
        db.execute("DROP TRIGGER market_snapshots_no_update")
        db.execute("UPDATE market_snapshots SET content_json=replace(content_json,'1.1001','1.2001')")
    probs = st.verify_integrity()
    assert any("hash mismatch" in p for p in probs) and any("missing market_snapshots_no_update" in p for p in probs)

def test_unknown_session_rejected_by_store(tmp_path):
    with pytest.raises(ValueError): mk(tmp_path).save_snapshot(S(session="TOKYO_LUNCH"))

def test_time_query_ordering_with_fractional_seconds(tmp_path):
    st = mk(tmp_path)
    ts = [T0, T0 + timedelta(microseconds=500000), T0 + timedelta(seconds=1)]
    for i, t in enumerate(ts): st.save_snapshot(S(f"s{i}", observed_at=t, received_at=t))
    got = st.snapshots_between("EURUSD", T0, T0 + timedelta(seconds=2))
    assert [g["snapshot_id"] for g in got] == ["s0", "s1", "s2"]
    assert len(st.snapshots_between("EURUSD", T0, T0 + timedelta(seconds=1))) == 2   # end exclusive

def test_connections_released(tmp_path):                          # file must be deletable (matters on Windows)
    st = mk(tmp_path); st.save_snapshot(S()); (tmp_path / "t.db").unlink()

def test_integrity_detects_column_edit_even_if_hash_untouched(tmp_path):
    st = mk(tmp_path); st.save_snapshot(S())
    with st.connect() as db:
        db.execute("DROP TRIGGER market_snapshots_no_update"); db.execute("UPDATE market_snapshots SET bid=1.5")
    assert any("column bid" in p for p in st.verify_integrity())


# ---- regression tests for independent-review findings
RAW_INSERT = ("INSERT OR REPLACE INTO market_snapshots(snapshot_id,observed_at_utc,received_at_utc,instrument,session,timeframe,"
              "bid,ask,source,schema_version,content_json,content_sha256,created_at_utc,chain_sha256) "
              "SELECT snapshot_id,observed_at_utc,received_at_utc,instrument,session,timeframe,1.0,ask,source,schema_version,"
              "content_json,content_sha256,created_at_utc,chain_sha256 FROM market_snapshots")

def test_insert_or_replace_is_blocked(tmp_path):
    st = mk(tmp_path); st.save_snapshot(S())
    with st.connect() as db:
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            db.execute(RAW_INSERT)
    with sqlite3.connect(st.path) as raw:            # even a connection WITHOUT our pragmas cannot replace
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            raw.execute(RAW_INSERT)
    assert st.verify_integrity() == []

def test_deleting_a_middle_row_breaks_chain(tmp_path):
    st = mk(tmp_path)
    for i in range(3): st.save_snapshot(S(f"s{i}"))
    with st.connect() as db:
        db.execute("DROP TRIGGER market_snapshots_no_delete"); db.execute("DELETE FROM market_snapshots WHERE snapshot_id='s1'")
    assert any("chain broken" in p for p in st.verify_integrity())

def test_head_hash_detects_deleting_newest_row(tmp_path):
    st = mk(tmp_path); st.save_snapshot(S("a")); st.save_snapshot(S("b")); head = st.head_hash("market_snapshots")
    with st.connect() as db:
        db.execute("DROP TRIGGER market_snapshots_no_delete"); db.execute("DELETE FROM market_snapshots WHERE snapshot_id='b'")
    assert st.head_hash("market_snapshots") != head          # externally recorded head no longer matches

def test_untracked_columns_are_checked(tmp_path):
    st = mk(tmp_path); st.save_snapshot(S())
    with st.connect() as db:
        db.execute("DROP TRIGGER market_snapshots_no_update")
        db.execute("UPDATE market_snapshots SET observed_at_utc='2030-01-01T00:00:00.000000Z', instrument='GBPUSD', session='NY_OPEN'")
    p = " ".join(st.verify_integrity())
    assert "observed_at_utc" in p and "column instrument" in p and "column session" in p

def test_trigger_replaced_by_noop_is_detected(tmp_path):
    st = mk(tmp_path); st.save_snapshot(S())
    with st.connect() as db:
        db.execute("DROP TRIGGER market_snapshots_no_update")
        db.execute("CREATE TRIGGER market_snapshots_no_update BEFORE UPDATE ON market_snapshots BEGIN SELECT 1; END")
    assert any("body was changed" in p for p in st.verify_integrity())

def test_dropped_table_reported_not_raised(tmp_path):
    st = mk(tmp_path)
    with st.connect() as db: db.execute("DROP TABLE cost_models")
    assert any("cost_models: table missing" in p for p in st.verify_integrity())

def test_naive_datetime_rejected_in_range_query(tmp_path):
    st = mk(tmp_path)
    with pytest.raises(ValueError): st.snapshots_between("EURUSD", datetime(2026, 1, 1), T0)

def test_latest_cost_model_filters_by_model_id_and_prefers_higher_version(tmp_path):
    st = mk(tmp_path); st.save_instrument(EUR)
    st.save_cost_model(CostModel("XM_A", "EURUSD", 1.0, effective_from=T0, broker="XM"))
    st.save_cost_model(CostModel("SCEN_A", "EURUSD", 0.0, effective_from=T0 + timedelta(days=1), broker="SIM"))
    later = T0 + timedelta(days=5)
    assert st.latest_cost_model("EURUSD", later)["model_id"] == "SCEN_A"                   # unfiltered: latest wins
    assert st.latest_cost_model("EURUSD", later, model_id="XM_A")["spread_pips"] == 1.0
    assert st.latest_cost_model("EURUSD", later, broker="XM")["model_id"] == "XM_A"
    st.save_cost_model(CostModel("XM_A", "EURUSD", 2.0, effective_from=T0, broker="XM", version=2))
    assert st.latest_cost_model("EURUSD", later, model_id="XM_A")["spread_pips"] == 2.0     # same time -> higher version

def test_int_float_resave_is_idempotent(tmp_path):
    st = mk(tmp_path)
    assert st.save_snapshot(S(bid=1, ask=2)) == "inserted" and st.save_snapshot(S(bid=1.0, ask=2.0)) == "unchanged"

def test_schema_version_mismatch_refused(tmp_path):
    st = mk(tmp_path)
    with st.connect() as db:
        db.execute("DROP TRIGGER schema_meta_no_update"); db.execute("UPDATE schema_meta SET value='1'")
    with pytest.raises(ValueError, match="schema_version"): Phase1Store(tmp_path / "t.db", clock=CLOCK)

def test_empty_valid_sessions_is_respected(tmp_path):
    with pytest.raises(ValueError): Phase1Store(tmp_path / "e.db", valid_sessions=[]).save_snapshot(S())
