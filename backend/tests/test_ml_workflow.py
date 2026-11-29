import pandas as pd
import json
from pathlib import Path
import joblib

from backend.app.services.ml_workflow import (
    APPROVAL_GATE,
    assess_row_applicability,
    applicability_domain,
    canonical_hash,
    dataset_validation,
    evaluate_with_groupkfold,
)
from backend.app.services.scientific_validation import (
    cohort_reconciliation,
    dataset_lineage,
    parameter_registry,
    scientific_validation_report,
)


def test_dataset_validation_reports_real_protected_cohort_without_approval():
    result = dataset_validation()
    assert result["dimensions"] == {"rows": 1241, "columns": 25}
    assert result["doi_group_count"] == 50
    assert result["target"]["zero_capacity_count"] == 10
    assert result["protected_dataset_hash_matches"] is True
    assert result["approval_status"] == "rejected"
    assert "NOT APPROVED" in result["approval_gate"]
    assert "doi" not in [feature["name"] for feature in result["core_feature_manifest"]]
    assert result["scientifically_validated"] is False
    assert result["supervised_ml_eligible"] is False


def test_groupkfold_evaluation_is_reproducible_and_leakage_safe():
    rows = []
    for doi in range(10):
        for record in range(12):
            rows.append({
                "support": ["Silica", "Carbon"][record % 2],
                "amine1": ["PEI", "TEPA"][doi % 2],
                "organic_pct": 10.0 + record,
                "bet": 500.0 + doi,
                "pore_vol": 1.0 + record * 0.01,
                "pore_diam": 5.0,
                "temp_c": 25.0 + record,
                "co2_vol": 10.0,
                "rh": 0.0,
                "capacity": 1.0 + doi * 0.1 + record * 0.01,
                "publication_group_for_split": f"10.1000/{doi}",
            })
    frame = pd.DataFrame(rows)
    features = ["support", "amine1", "organic_pct", "bet", "pore_vol", "pore_diam", "temp_c", "co2_vol", "rh"]
    first = evaluate_with_groupkfold(frame, features=features)
    second = evaluate_with_groupkfold(frame, features=features)
    assert first["status"] == "completed"
    assert set(first["fold_metrics"]) >= {"DummyRegressor", "Ridge", "RandomForest", "SVR", "MLP"}
    assert first["fold_metrics"]["Ridge"]["mean"]["mae"] >= 0
    assert first["summary_metrics"] == second["summary_metrics"]
    assert first["reproducibility"]["doi_feature_usage"] == "grouping only"


def test_doi_and_post_outcome_features_are_rejected():
    frame = pd.DataFrame({
        "publication_group_for_split": ["a"] * 5 + ["b"] * 5,
        "doi": ["a"] * 5 + ["b"] * 5,
        "capacity": range(10),
        "support": ["Silica"] * 10,
        "amine_eff": range(10),
    })
    try:
        evaluate_with_groupkfold(frame, features=["doi"])
    except ValueError as error:
        assert "DOI" in str(error)
    else:
        raise AssertionError("DOI was accepted as a predictor")

    try:
        evaluate_with_groupkfold(frame, features=["amine_eff"])
    except ValueError as error:
        assert "leakage" in str(error)
    else:
        raise AssertionError("Target-leakage feature was accepted")


def test_applicability_domain_warns_outside_training_range():
    frame = pd.DataFrame({
        "temp_c": [25, 30, 35],
        "support": ["Silica", "Carbon", "Carbon"],
    })
    domain = applicability_domain(frame, ["temp_c", "support"])
    inside = assess_row_applicability({"temp_c": 30, "support": "Silica"}, domain)
    outside = assess_row_applicability({"temp_c": 100, "support": "NewSupport"}, domain)
    assert inside["in_domain"] is True
    assert outside["in_domain"] is False
    assert any("outside training range" in warning for warning in outside["warnings"])
    assert any("category not observed" in warning for warning in outside["warnings"])


def test_canonical_hash_is_reproducible():
    assert canonical_hash({"b": 2, "a": 1}) == canonical_hash({"a": 1, "b": 2})


def test_phase4_dataset_lineage_reconciles_protected_counts_and_hashes():
    lineage = dataset_lineage()
    assert lineage["raw_source"]["shape"] == {"rows": 1336, "columns": 30}
    assert lineage["protected_hashes"]["raw_matches"] is True
    assert lineage["protected_hashes"]["cleaned_matches"] is True
    assert lineage["protected_hashes"]["modeling_matches"] is True
    assert lineage["counts"]["raw_rows"] == 1336
    assert lineage["counts"]["modeling_rows"] == 1241
    assert lineage["counts"]["modeling_columns"] == 25
    assert lineage["counts"]["doi_groups"] == 50
    assert lineage["target"]["provenance_status"] == "unverified"


def test_phase4_parameter_registry_has_units_sources_and_validation_status():
    registry = parameter_registry()
    assert registry["parameter_count"] >= 19
    for item in registry["parameters"]:
        assert item["parameter"]
        assert item["verification_status"]
        assert item["project_module"]


def test_phase4_scientific_validation_remains_partial_and_ml_blocked():
    report = scientific_validation_report()
    assert report["scientifically_validated"] is False
    assert report["ml_governance"]["model_training"] == "blocked"
    assert report["ml_governance"]["model_serving"] == "blocked"
    assert report["ml_governance"]["source_verified_record_count"] == 0


def test_phase_continuation_reconciles_52_raw_dois_to_50_modeling_dois():
    reconciliation = cohort_reconciliation()
    counts = reconciliation["counts"]
    assert counts["raw_rows"] == 1336
    assert counts["raw_normalized_doi_groups"] == 52
    assert counts["cleaned_rows"] == 1336
    assert counts["cleaned_normalized_doi_groups"] == 52
    assert counts["modeling_rows"] == 1241
    assert counts["modeling_doi_groups"] == 50
    assert counts["primary_source_registry_doi_groups"] == 50
    absent = reconciliation["group_deltas"]["cleaned_but_not_modeling"]
    assert absent == [
        "10.1016/j.seppur.2023.124580",
        "10.1246/bcsj.20160286",
    ]
    assert reconciliation["formula"]["working_formula_capacity_rows"] == 92
    assert reconciliation["formula"]["modeling_target_formula_rows"] == 0


def test_phase5_exploratory_artifacts_are_reproducible_and_loadable():
    root = Path(__file__).resolve().parents[2]
    artifact = root / "artifacts" / "phase5" / "phase5_exploratory_best.joblib"
    manifest_path = root / "artifacts" / "phase5" / "phase5_exploratory_manifest.json"
    metrics_path = root / "reports" / "phase5" / "phase5_ml_metrics.json"
    assert artifact.is_file()
    assert manifest_path.is_file()
    assert metrics_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert manifest["track"] == "EXPLORATORY — NOT SCIENTIFICALLY VALIDATED"
    assert manifest["observation_count"] == 1238
    assert manifest["doi_group_count"] == 50
    assert manifest["approval_status"] == "exploratory_not_approved"
    assert metrics["track_a"]["decision"] == "NO_TRAINING"
    assert metrics["track_b"]["decision"] == "TRAIN_EXPLORATORY"

    pipeline = joblib.load(artifact)
    prediction = pipeline.predict(pd.DataFrame([{
        "organic_pct": 40.0,
        "bet": 500.0,
        "pore_vol": 1.0,
        "pore_diam": 5.0,
        "temp_c": 25.0,
        "co2_vol": 10.0,
        "rh": 0.0,
        "support": "Silica",
        "amine1": "PEI",
    }]))
    assert len(prediction) == 1
    assert bool(pd.notna(prediction[0]))
    assert abs(float(prediction[0])) < 1000


def test_phase5_metrics_and_fold_predictions_preserve_group_integrity():
    root = Path(__file__).resolve().parents[2]
    metrics = json.loads((root / "reports" / "phase5" / "phase5_ml_metrics.json").read_text(encoding="utf-8"))
    predictions = json.loads((root / "artifacts" / "phase5" / "phase5_fold_predictions.json").read_text(encoding="utf-8"))
    assert set(metrics["metrics"]) >= {"DummyRegressor", "Ridge", "RandomForest", "HistGradientBoosting", "SVR", "XGBoost"}

    for model_name, result in metrics["metrics"].items():
        assert len(result["fold_metrics"]) == 5
        for fold in result["fold_metrics"]:
            assert fold["train_group_count"] >= 39
            assert fold["test_group_count"] >= 9
            assert fold["train_row_count"] + fold["test_row_count"] == 1238

    best = metrics["selected_model"]
    assert predictions["track"] == "EXPLORATORY"
    assert len(predictions["fold_predictions"][best]) == 1238
    assert any(row["residual"] == row["actual"] - row["predicted"] for row in predictions["fold_predictions"][best])
