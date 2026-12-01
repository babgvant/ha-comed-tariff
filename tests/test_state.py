import json
from dataclasses import replace

import pytest

from custom_components.comed_tariff.engine import Snapshot, ValidationError, month
from custom_components.comed_tariff.state import (
    activate,
    empty_state,
    failure,
    load_state,
    material_change,
    stale,
)


def test_failure_month_rollover_and_restart(november):
    state = activate(empty_state(), [november], november.period, "2026-11-01T06:00:00+00:00")
    failed = failure(state, "2026-12-01T06:00:00+00:00", "timeout")
    assert failed["active"] == state["active"]
    assert state["error"] is None
    restored = load_state(json.loads(json.dumps(failed)))
    assert Snapshot.from_dict(restored["active"]) == november
    assert stale(restored, month("2026-12"))
    assert not stale(state, month("2026-11"))
    assert stale(restored, month("2026-11"), True)


def test_future_activation_without_premature_use(november):
    december = replace(
        november,
        period=month("2026-12"),
        components=tuple(
            replace(c, valid_from=month("2026-12"), valid_to=month("2026-12"))
            for c in november.components
        ),
    )
    state = activate(empty_state(), [november, december], november.period, "first")
    assert state["active"]["period"] == "2026-11-01"
    assert len(state["future"]) == 1
    advanced = activate(state, [Snapshot.from_dict(state["future"][0])], december.period, "second")
    assert advanced["active"]["period"] == "2026-12-01"
    assert state["active"]["period"] == "2026-11-01"


def test_unchanged_does_not_change_activation(november):
    state = activate(empty_state(), [november], november.period, "first")
    same = replace(
        november, components=tuple(replace(c, retrieved_at="second") for c in november.components)
    )
    again = activate(state, [same], november.period, "second")
    assert again["last_updated"] == "first"
    assert again["last_checked"] == "second"


def test_quarantine_keeps_lkg(november):
    state = activate(empty_state(), [november], november.period, "first")
    quarantined = failure(state, "second", "Review required", november)
    assert quarantined["active"] == state["active"]
    assert quarantined["quarantine"] == november.to_dict()
    assert not material_change(november, november, ".05")


def test_explicit_schema_migration(november):
    assert (
        load_state({"schema_version": 0, "last_good": november.to_dict()})["active"]
        == november.to_dict()
    )
    with pytest.raises(ValidationError, match="Unsupported storage"):
        load_state({"schema_version": 99})


def test_never_validated_stays_unavailable():
    assert failure(empty_state(), "now", "bad PDF")["active"] is None


def test_missing_current_components_do_not_report_success(november):
    state = activate(empty_state(), [november], november.period, "first")
    rejected = activate(state, [], november.period, "second")
    assert rejected["active"] == state["active"]
    assert rejected["error"] is not None
