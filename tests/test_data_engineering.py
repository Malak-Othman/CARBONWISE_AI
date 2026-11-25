import pandas as pd
import pytest

from src.data_engineering import (
    DEFINITIONS,
    _classify_records,
    _normalise_value,
    classify_eligibility,
    normalise_doi,
    validate_verification_records,
)


def test_doi_normalization_removes_resolver_without_changing_identity():
    assert normalise_doi(" HTTPS://DX.DOI.ORG/10.1234/AbC ") == "10.1234/abc"


def test_numeric_cleaning_does_not_convert_units_and_preserves_missing():
    assert _normalise_value(202, DEFINITIONS["capacity"]) == 202.0
    assert _normalise_value("-", DEFINITIONS["capacity"]) is None


@pytest.mark.parametrize(
    ("audit_status", "missing", "duplicate", "expected"),
    [
        ("UNRESOLVED", False, False, "unresolved"),
        ("EXCLUDE_PENDING_SOURCE_VERIFICATION", False, False, "excluded_formula_derived"),
        ("NO_TARGET_FORMULA", True, False, "missing_target"),
        ("NO_TARGET_FORMULA", False, True, "exact_duplicate_copy"),
        ("NO_TARGET_FORMULA", False, False, "eligible"),
    ],
)
def test_eligibility_rules_exclude_unresolved_and_preserve_decision_order(
    audit_status, missing, duplicate, expected
):
    status, _ = classify_eligibility(audit_status, missing, duplicate)
    assert status == expected


def test_verification_table_must_cover_all_non_excluded_formula_rows():
    excluded = set(range(417, 424))
    audited_rows = [*range(100, 185), *sorted(excluded)]
    audit_rows = [
        {
            "excel_row": str(row),
            "status": "EXCLUDE_PENDING_SOURCE_VERIFICATION" if row in excluded else "PENDING",
        }
        for row in audited_rows
    ]
    verification_rows = [
        {
            "record_or_row_identifier": f"Excel row {row}",
            "verification_status": "Unresolved",
        }
        for row in audited_rows
        if row not in excluded
    ]
    audit, verification = validate_verification_records(audit_rows, verification_rows)
    assert len(audit) == 92
    assert len(verification) == 85

    with pytest.raises(ValueError, match="Expected 85"):
        validate_verification_records(audit_rows, verification_rows[:-1])


def test_duplicate_records_are_flagged_not_deleted():
    base = {
        "doi": "10.1/example",
        "support": "SBA-15",
        "amine1": "TEPA",
        "amine_ratio_raw": "1:1:1",
        "mw": 189.0,
        "organic_pct": 40.0,
        "n_content": 5.0,
        "additive2": "0",
        "additive3": "0",
        "add2_ratio": 0.0,
        "add3_ratio": 0.0,
        "oh_to_n": 0.0,
        "bet": 500.0,
        "pore_vol": 0.5,
        "pore_diam": 4.0,
        "rh": 0.0,
        "co2_vol": 0.04,
        "flow": 100.0,
        "ads_time": 60.0,
        "temp_c": 25.0,
        "capacity": 1.0,
        "cycle_n": None,
        "des_temp": None,
        "source_excel_row": 2,
        "formula__capacity": "",
    }
    duplicate = dict(base, source_excel_row=3)
    conflicting = dict(base, source_excel_row=4, capacity=1.5)
    frame = pd.DataFrame([base, duplicate, conflicting])

    result = _classify_records(frame, {}, {})

    assert len(result) == 3
    assert result.loc[result["source_excel_row"] == 3, "eligibility_status"].item() == "exact_duplicate_copy"
    assert set(result["repeat_class"]) == {"exact_duplicate", "repeat_conflicting_capacity"}
    assert result["source_excel_row"].tolist() == [2, 3, 4]
