import json
from pathlib import Path

from backend.app.services.synthetic_dataset_import import validate_synthetic_dataset


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "synthetic_engineering_dataset.json"


def test_synthetic_dataset_fixture_is_accepted():
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    response = validate_synthetic_dataset(payload)
    assert response["status"] == "ready"
    assert len(response["accepted"]) == 3
    assert response["rejected"] == []
    assert response["unmapped"] == []
    assert response["dataset_hash"]


def test_synthetic_dataset_rejects_missing_unit_and_unknown_classification():
    response = validate_synthetic_dataset({
        "dataset_version": "invalid-fixture",
        "data_classification": "ASSUMED_SYNTHETIC",
        "economics": [
            {"parameter": "installed_capex", "value": 1_000_000},
            {
                "parameter": "annual_opex",
                "value": 100,
                "unit": "USD/year",
                "data_classification": "MEASURED",
            },
        ],
    })
    assert response["status"] == "blocked"
    assert len(response["rejected"]) == 2
    assert any("unit" in item["reason"] for item in response["rejected"])
    assert any("classification" in item["reason"] for item in response["rejected"])


def test_synthetic_dataset_reports_unmapped_domains():
    response = validate_synthetic_dataset({
        "dataset_version": "unmapped-fixture",
        "data_classification": "ASSUMED_SYNTHETIC",
        "unknown_domain": [
            {"parameter": "unknown", "value": 1, "unit": "unit", "data_classification": "ASSUMED_SYNTHETIC"}
        ],
    })
    assert response["status"] == "completed_with_warnings"
    assert response["accepted"] == []
    assert response["unmapped"][0]["domain"] == "unknown_domain"
