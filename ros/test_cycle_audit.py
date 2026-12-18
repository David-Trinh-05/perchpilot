"""Regressions against the seven public SITL batches."""
import pytest

from cycle_audit import DATA, audit, read


def test_rearm_does_not_imply_recovery():
    rows = read(DATA)
    summary = audit(rows)
    assert sum(b["n"] for b in summary.values()) == 90
    assert summary["main_rust_v15"]["incomplete"] == [4]
    trial = next(r for r in rows if r["batch"] == "main_rust_v15" and r["trial"] == 4)
    assert trial["success"] and trial["rearm_ok"] and not trial["recovered"]
    trial["cycle_complete"] = True
    with pytest.raises(ValueError, match="inconsistent"):
        audit(rows)


def test_no_silent_drop_or_duplicate():
    rows = read(DATA)
    for bad in (rows[1:], rows + rows[:1]):
        with pytest.raises(ValueError, match="missing or duplicate"):
            audit(bad)


def test_recheck_touch_and_preserve_unknowns():
    rows = read(DATA)
    missed = next(r for r in rows if not r["motors_off"])
    assert missed["false_safe"] is None and missed["held"] is None
    valid = next(r for r in rows if r["cycle_complete"])
    valid["touch"]["vt_mps"] = 1.0
    with pytest.raises(ValueError, match="inconsistent"):
        audit(rows)
