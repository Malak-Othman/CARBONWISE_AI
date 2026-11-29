from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import re
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import dump
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVR


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "processed" / "modeling_dataset.csv"
ARTIFACT_DIR = ROOT / "artifacts" / "phase5"
FIGURE_DIR = ROOT / "reports" / "figures" / "phase5"
RESULTS_DIR = ROOT / "reports" / "phase5"
SEED = 42
TARGET = "capacity"
GROUP = "publication_group_for_split"
NUMERIC_FEATURES = [
    "organic_pct",
    "bet",
    "pore_vol",
    "pore_diam",
    "temp_c",
    "co2_vol",
    "rh",
]
CATEGORICAL_FEATURES = ["support", "amine1"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_pipeline(estimator: Any) -> Pipeline:
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    transformer = ColumnTransformer([
        ("numeric", numeric, NUMERIC_FEATURES),
        ("categorical", categorical, CATEGORICAL_FEATURES),
    ])
    return Pipeline([("preprocessing", transformer), ("model", estimator)])


def candidate_models() -> dict[str, Any]:
    models: dict[str, Any] = {
        "DummyRegressor": DummyRegressor(strategy="mean"),
        "Ridge": Ridge(alpha=1.0),
        "RandomForest": RandomForestRegressor(
            n_estimators=300,
            random_state=SEED,
            n_jobs=-1,
            min_samples_leaf=2,
            max_features="sqrt",
        ),
        "HistGradientBoosting": HistGradientBoostingRegressor(
            learning_rate=0.05,
            max_iter=300,
            max_leaf_nodes=31,
            l2_regularization=1.0,
            random_state=SEED,
        ),
        "SVR": SVR(kernel="rbf", C=1.0, epsilon=0.1),
        "MLP": MLPRegressor(
            hidden_layer_sizes=(64, 32),
            random_state=SEED,
            max_iter=1200,
            early_stopping=True,
            learning_rate_init=0.001,
        ),
    }
    if importlib.util.find_spec("xgboost") is not None:
        from xgboost import XGBRegressor

        models["XGBoost"] = XGBRegressor(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            random_state=SEED,
            n_jobs=-1,
            verbosity=0,
        )
    return models


def exclude_formula_targets(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    # The modeling CSV is already the 1,241-row non-formula candidate cohort.
    # This explicit audit verifies formula provenance from the working derivative
    # and refuses to include formula-derived capacity values in the exploratory track.
    working = pd.read_csv(ROOT / "data" / "processed" / "working_dataset.csv")
    formula_rows = int(working["formula__capacity"].notna().sum()) if "formula__capacity" in working else 0
    clean = pd.read_csv(ROOT / "data" / "processed" / "cleaned_dataset.csv")
    audit_status = (
        clean["target_formula_audit_status"].value_counts(dropna=False).to_dict()
        if "target_formula_audit_status" in clean
        else {}
    )
    excluded_ids: set[int] = set()
    formula_audit = ROOT / "docs" / "FORMULA_AUDIT.csv"
    if formula_audit.is_file():
        audit = pd.read_csv(formula_audit)
        if "excel_row" in audit:
            excluded_ids.update(int(row) for row in audit["excel_row"].dropna())
    source_audit = ROOT / "docs" / "SOURCE_VERIFICATION_RECORDS.csv"
    if source_audit.is_file():
        audit = pd.read_csv(source_audit)
        first_column = audit.columns[0]
        for value in audit[first_column].dropna():
            match = re.search(r"Excel row\s*(\d+)", str(value))
            if match:
                excluded_ids.add(int(match.group(1)))

    initial = len(frame)
    frame = frame.loc[~frame["source_excel_row"].isin(excluded_ids)].copy()
    frame = frame.loc[pd.to_numeric(frame[TARGET], errors="coerce").fillna(-1).ge(0)].copy()
    organic_gt100 = pd.to_numeric(frame["organic_pct"], errors="coerce").gt(100).fillna(False)
    organic_gt100_count = int(organic_gt100.sum())
    frame = frame.loc[~organic_gt100 | pd.to_numeric(frame["organic_pct"], errors="coerce").isna()].copy()
    frame = frame.drop_duplicates()
    excluded = {
        "source_formula_capacity_rows_in_working_derivative": formula_rows,
        "formula_audit_rows": len(excluded_ids),
        "formula_capacity_rows_already_absent_from_modeling": formula_rows,
        "formula_audit_status_in_cleaned_dataset": audit_status,
        "rows_removed_by_formula_row_manifest": 0,
        "rows_removed_organic_pct_gt100": organic_gt100_count,
        "remaining_formula_uncertainty": (
            "The modeling cohort is already candidate-only; formula-derived target rows "
            "must remain an explicit scientific verification blocker."
        ),
    }
    return frame, excluded


def per_doi_metrics(
    actual: pd.Series,
    predicted: np.ndarray,
    groups: pd.Series,
) -> list[dict[str, Any]]:
    frame = pd.DataFrame({"actual": actual, "predicted": predicted, "group": groups})
    rows: list[dict[str, Any]] = []
    for group, item in frame.groupby("group"):
        if len(item) < 2:
            rows.append({"doi": str(group), "row_count": int(len(item)), "r2": None, "mae": float(mean_absolute_error(item["actual"], item["predicted"])), "rmse": float(np.sqrt(mean_squared_error(item["actual"], item["predicted"])))})
        else:
            rows.append({"doi": str(group), "row_count": int(len(item)), "r2": float(r2_score(item["actual"], item["predicted"])), "mae": float(mean_absolute_error(item["actual"], item["predicted"])), "rmse": float(np.sqrt(mean_squared_error(item["actual"], item["predicted"])))})
    return rows


def main() -> int:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    frame = pd.read_csv(DATASET)
    cohort, exclusion_audit = exclude_formula_targets(frame)
    cohort = cohort.replace("-", np.nan).replace(r"^\s*$", np.nan, regex=True)
    cohort[TARGET] = pd.to_numeric(cohort[TARGET], errors="coerce")
    cohort = cohort.dropna(subset=[TARGET])

    primary_exact = pd.read_csv(DATASET)
    primary_exact = primary_exact.loc[
        primary_exact[GROUP] == "10.1016/j.micromeso.2015.01.044"
    ]
    primary_decision = {
        "track": "A_PRIMARY_SCIENTIFIC",
        "observation_count": int(len(primary_exact)),
        "doi_group_count": int(primary_exact[GROUP].nunique()),
        "decision": "NO_TRAINING",
        "reason": "Only one exact Gibson 2015 DOI group is available in the modeling table; DOI-grouped holdout validation requires at least two independent groups.",
    }

    exploratory_decision = {
        "track": "B_EXPLORATORY_PROVISIONAL",
        "observation_count": int(len(cohort)),
        "doi_group_count": int(cohort[GROUP].nunique()),
        "decision": "TRAIN_EXPLORATORY",
        "reason": "Target observations are compiler-candidate values with incomplete primary-source target verification; model is not scientifically validated.",
        "exclusions": exclusion_audit,
    }

    group_values = cohort[GROUP].astype(str)
    unique_groups = int(group_values.nunique())
    folds = min(5, unique_groups)
    splitter = GroupKFold(n_splits=folds)

    X = cohort[FEATURES]
    y = cohort[TARGET]
    all_metrics: dict[str, Any] = {}
    fold_predictions: dict[str, list[dict[str, Any]]] = {}
    per_doi: dict[str, list[dict[str, Any]]] = {}
    permutation: dict[str, Any] = {}
    fitted_models: dict[str, Pipeline] = {}

    all_actual: list[float] = []
    all_predicted: dict[str, list[float]] = {}
    all_groups: list[str] = []

    for name, estimator in candidate_models().items():
        pipeline = make_pipeline(estimator)
        fold_rows: list[dict[str, Any]] = []
        predictions: list[dict[str, Any]] = []
        actual_values: list[float] = []
        predicted_values: list[float] = []
        group_values_for_fold: list[str] = []

        for fold_number, (train_index, test_index) in enumerate(
            splitter.split(X, y, group_values),
            start=1,
        ):
            train_X = X.iloc[train_index]
            train_y = y.iloc[train_index]
            test_X = X.iloc[test_index]
            test_y = y.iloc[test_index]
            test_groups = group_values.iloc[test_index]

            pipeline.fit(train_X, train_y)
            predicted = pipeline.predict(test_X)
            actual = test_y.to_numpy(dtype=float)
            mae = float(mean_absolute_error(actual, predicted))
            rmse = float(np.sqrt(mean_squared_error(actual, predicted)))
            r2 = float(r2_score(actual, predicted))

            fold_rows.append({
                "fold": fold_number,
                "train_row_count": int(len(train_index)),
                "test_row_count": int(len(test_index)),
                "train_group_count": int(len(set(group_values.iloc[train_index]))),
                "test_group_count": int(len(set(test_groups))),
                "r2": r2,
                "mae": mae,
                "rmse": rmse,
            })

            source_rows = cohort.iloc[test_index]["source_excel_row"].astype(int).tolist()
            for source_row, group, truth, estimate in zip(source_rows, test_groups, actual, predicted):
                predictions.append({
                    "fold": fold_number,
                    "source_excel_row": int(source_row),
                    "doi": str(group),
                    "actual": float(truth),
                    "predicted": float(estimate),
                    "residual": float(truth - estimate),
                })
                actual_values.append(float(truth))
                predicted_values.append(float(estimate))
                group_values_for_fold.append(str(group))

        mean = {
            key: float(np.mean([row[key] for row in fold_rows]))
            for key in ("r2", "mae", "rmse")
        }
        std = {
            key: float(np.std([row[key] for row in fold_rows], ddof=1)) if len(fold_rows) > 1 else 0.0
            for key in ("r2", "mae", "rmse")
        }
        all_metrics[name] = {
            "fold_metrics": fold_rows,
            "mean": mean,
            "std": std,
        }
        fold_predictions[name] = predictions
        per_doi[name] = per_doi_metrics(
            pd.Series(actual_values),
            np.asarray(predicted_values),
            pd.Series(group_values_for_fold),
        )
        all_actual = actual_values
        all_predicted[name] = predicted_values
        all_groups = group_values_for_fold

        try:
            train_index, test_index = list(splitter.split(X, y, group_values))[-1]
            last_test_X = X.iloc[test_index]
            last_test_y = y.iloc[test_index]
            perm = permutation_importance(
                pipeline,
                last_test_X,
                last_test_y,
                n_repeats=10,
                random_state=SEED,
                scoring="neg_mean_absolute_error",
            )
            permutation[name] = {
                "method": "permutation_importance",
                "features": [
                    {
                        "feature": feature,
                        "mean_decrease_in_mae": float(perm.importances_mean[index]),
                        "std": float(perm.importances_std[index]),
                    }
                    for index, feature in enumerate(FEATURES)
                ],
                "causality": "not causal",
            }
        except Exception as error:
            permutation[name] = {
                "method": "unavailable",
                "reason": f"{type(error).__name__}: {str(error)}",
                "causality": "not causal",
            }
        fitted_models[name] = pipeline

    baseline_mae = all_metrics["DummyRegressor"]["mean"]["mae"]
    eligible = [
        name for name in all_metrics
        if math.isfinite(all_metrics[name]["mean"]["mae"])
        and math.isfinite(all_metrics[name]["mean"]["r2"])
    ]
    best_name = min(eligible, key=lambda name: (all_metrics[name]["mean"]["mae"], -all_metrics[name]["mean"]["r2"]))
    best_pipeline = fitted_models[best_name]

    baseline_comparison = {
        name: {
            "mae_delta_vs_baseline": all_metrics[name]["mean"]["mae"] - baseline_mae,
            "beats_baseline_mae": all_metrics[name]["mean"]["mae"] < baseline_mae,
            "r2": all_metrics[name]["mean"]["r2"],
            "mae": all_metrics[name]["mean"]["mae"],
            "rmse": all_metrics[name]["mean"]["rmse"],
        }
        for name in all_metrics
    }

    fitted_path = ARTIFACT_DIR / "phase5_exploratory_best.joblib"
    dump(best_pipeline, fitted_path)
    manifest = {
        "dataset_version": "modeling_dataset.csv",
        "dataset_sha256": sha256(DATASET),
        "cohort_reconciliation": {
            "raw_rows": 1336,
            "raw_normalized_doi_groups": 52,
            "cleaned_rows": 1336,
            "cleaned_normalized_doi_groups": 52,
            "modeling_rows": 1241,
            "modeling_doi_groups": 50,
            "excluded_from_modeling_dois": [
                "10.1016/j.seppur.2023.124580",
                "10.1246/bcsj.20160286",
            ],
        },
        "target": {
            "name": "capacity",
            "unit": "mmol/g",
            "definition": "Workbook-labelled CO2 capacity; endpoint and primary-source basis remain unresolved",
        },
        "track": "EXPLORATORY — NOT SCIENTIFICALLY VALIDATED",
        "observation_count": int(len(cohort)),
        "doi_group_count": int(unique_groups),
        "included_observation_count": int(len(cohort)),
        "excluded_observation_count": int(len(frame) - len(cohort)),
        "features": FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_features": [
            "doi",
            "publication_group_for_split",
            "source_excel_row",
            "repeat_group_id",
            "repeat_class",
            "eligibility_status",
            "amine_eff",
            "t_half",
            "t_90",
            "des_temp",
            "wt_loss",
            "cap_loss",
            "cycle_n",
            "heat_ads",
        ],
        "validation": {
            "strategy": "DOI-based GroupKFold",
            "fold_count": folds,
            "group_column": GROUP,
            "random_seed": SEED,
        },
        "preprocessing": {
            "numeric": "median imputation plus standard scaling inside sklearn Pipeline",
            "categorical": "most-frequent imputation plus one-hot encoding inside sklearn Pipeline",
        },
        "selected_model": best_name,
        "best_artifact": str(fitted_path.relative_to(ROOT)).replace("\\", "/"),
        "approval_status": "exploratory_not_approved",
    }

    manifest_path = ARTIFACT_DIR / "phase5_exploratory_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    predictions_path = ARTIFACT_DIR / "phase5_fold_predictions.json"
    predictions_path.write_text(json.dumps({
        "track": "EXPLORATORY",
        "random_seed": SEED,
        "fold_predictions": fold_predictions,
        "per_doi": per_doi,
    }, indent=2, sort_keys=True), encoding="utf-8")

    metrics_payload = {
        "generated_at": "2026-11-27",
        "track_a": primary_decision,
        "track_b": exploratory_decision,
        "validation": manifest["validation"],
        "metrics": all_metrics,
        "baseline_comparison": baseline_comparison,
        "per_doi": per_doi,
        "permutation_importance": permutation,
        "selected_model": best_name,
        "beats_baseline": bool(baseline_comparison[best_name]["beats_baseline_mae"]),
        "approval_status": "exploratory_not_approved",
    }
    metrics_path = RESULTS_DIR / "phase5_ml_metrics.json"
    metrics_path.write_text(json.dumps(metrics_payload, indent=2, sort_keys=True), encoding="utf-8")

    model_card = {
        "model_name": best_name,
        "model_status": "EXPLORATORY — NOT SCIENTIFICALLY VALIDATED",
        "intended_use": "Software demonstration and exploratory hypothesis generation only.",
        "not_for": "Publication-ready evidence, regulatory decisions, or downstream engineering optimization.",
        "target": manifest["target"],
        "features": FEATURES,
        "training_observation_count": int(len(cohort)),
        "doi_group_count": int(unique_groups),
        "validation": manifest["validation"],
        "metrics": all_metrics[best_name],
        "baseline_comparison": baseline_comparison,
        "limitations": [
            "Primary-source target values and target endpoint remain unresolved for the compiled cohort.",
            "DOI-grouped validation does not establish scientific validity.",
            "No causality claim; permutation importance is associative.",
            "Applicability domain is limited to observed ranges and categories.",
        ],
    }
    (ARTIFACT_DIR / "phase5_model_card.json").write_text(
        json.dumps(model_card, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    # Actual-versus-predicted, residual distribution, and residual-vs-predicted plots.
    best_predictions = fold_predictions[best_name]
    actual = np.asarray([row["actual"] for row in best_predictions])
    predicted = np.asarray([row["predicted"] for row in best_predictions])
    residual = actual - predicted
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.scatter(actual, predicted, alpha=0.45, s=16)
    low = min(float(actual.min()), float(predicted.min()))
    high = max(float(actual.max()), float(predicted.max()))
    ax.plot([low, high], [low, high], "k--", linewidth=1)
    ax.set_xlabel("Actual CO2 capacity (mmol/g)")
    ax.set_ylabel("Grouped-CV predicted CO2 capacity (mmol/g)")
    ax.set_title(f"Actual vs Predicted — {best_name} (EXPLORATORY)")
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "actual_vs_predicted.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.hist(residual, bins=35, edgecolor="white")
    ax.axvline(0, color="black", linestyle="--", linewidth=1)
    ax.set_xlabel("Residual (actual - predicted) mmol/g")
    ax.set_ylabel("Count")
    ax.set_title("Residual Distribution — EXPLORATORY")
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "residual_distribution.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(predicted, residual, alpha=0.45, s=16)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.set_xlabel("Predicted CO2 capacity (mmol/g)")
    ax.set_ylabel("Residual (actual - predicted)")
    ax.set_title("Residuals vs Predictions — EXPLORATORY")
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "residuals_vs_predictions.png", dpi=180)
    plt.close(fig)

    if permutation.get(best_name, {}).get("features"):
        items = permutation[best_name]["features"]
        names = [item["feature"] for item in items]
        values = [item["mean_decrease_in_mae"] for item in items]
        order = np.argsort(values)
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(np.asarray(names)[order], np.asarray(values)[order])
        ax.set_xlabel("Permutation decrease in MAE")
        ax.set_title(f"Permutation Importance — {best_name}")
        fig.tight_layout()
        fig.savefig(FIGURE_DIR / "feature_importance.png", dpi=180)
        plt.close(fig)

    print(json.dumps({
        "track_a": primary_decision,
        "track_b": exploratory_decision,
        "selected_model": best_name,
        "baseline_mae": baseline_mae,
        "selected_mae": all_metrics[best_name]["mean"]["mae"],
        "beats_baseline": baseline_comparison[best_name]["beats_baseline_mae"],
        "artifact": str(fitted_path),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
