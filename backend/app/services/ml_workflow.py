from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR


ROOT = Path(__file__).resolve().parents[3]
MODELING_DATASET = ROOT / "data" / "processed" / "modeling_dataset.csv"
MODELING_SHA256 = "373f16f76fadd1e83fcabdda673d9cc5ea751147047af3e3ec60b9ee100fe50b"
APPROVAL_GATE = "NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION"
CORE_FEATURES = [
    "support",
    "amine1",
    "organic_pct",
    "bet",
    "pore_vol",
    "pore_diam",
    "temp_c",
    "co2_vol",
    "rh",
]
TARGET = "capacity"


def canonical_hash(value: dict[str, Any]) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dataset_validation() -> dict[str, Any]:
    frame = pd.read_csv(MODELING_DATASET)
    sha256 = file_sha256(MODELING_DATASET)
    doi_values = frame["publication_group_for_split"] if "publication_group_for_split" in frame else pd.Series(dtype="object")
    missing = {column: int(frame[column].isna().sum()) for column in CORE_FEATURES if column in frame}
    zero_count = int((frame[TARGET] == 0).sum()) if TARGET in frame else None
    negative_count = int((frame[TARGET] < 0).sum()) if TARGET in frame else None
    duplicate_count = int(frame.duplicated().sum())
    unresolved = [
        "Primary-source target endpoint is not established for every DOI.",
        "Equilibrium, finite-time, and maximum capacity are not comparably defined.",
        "Source-specific units, conditions, and pressure basis are not fully verified.",
        "No approved source-verification and target-comparability evidence is present.",
    ]
    return {
        "dataset_identifier": "data/processed/modeling_dataset.csv",
        "dataset_sha256": sha256,
        "protected_dataset_hash_matches": sha256 == MODELING_SHA256,
        "scientific_validation_status": "partial",
        "scientifically_validated": False,
        "supervised_ml_eligible": False,
        "source_verification": {
            "primary_source_match_count": 0,
            "source_verified_doi_count": 0,
            "unverified_doi_count": 48,
            "inaccessible_doi_count": 2,
            "target_endpoint_status": "unresolved",
            "target_unit_basis_status": "unresolved",
        },
        "dataset_lineage": {
            "raw_identifier": "data/raw/dataset.xlsx",
            "raw_sha256": "b0bf4755ee323edee199aac75686a66fb88972fa8dedb30e0c00d3ced12d32ce",
            "cleaned_identifier": "data/processed/cleaned_dataset.csv",
            "cleaned_sha256": "b752aa7f00fa7ba00ea79775240046f7f171b176dff219e3a77f421b2018881b",
            "modeling_identifier": "data/processed/modeling_dataset.csv",
            "formula_values": "preserved separately and not treated as experimental measurements",
        },
        "dimensions": {"rows": int(len(frame)), "columns": int(len(frame.columns))},
        "target": {
            "name": "CO2 Capacity (mmol/g)",
            "column": TARGET,
            "summary": {
                "count": int(frame[TARGET].count()),
                "min": float(frame[TARGET].min()),
                "median": float(frame[TARGET].median()),
                "max": float(frame[TARGET].max()),
                "mean": float(frame[TARGET].mean()),
            },
            "zero_capacity_count": zero_count,
            "negative_capacity_count": negative_count,
        },
        "doi_group_count": int(doi_values.nunique(dropna=True)),
        "missing_values": missing,
        "duplicate_row_count": duplicate_count,
        "core_feature_manifest": [
            {"name": name, "role": "predictor", "source": "modeling_dataset.csv"}
            for name in CORE_FEATURES
        ],
        "excluded_target_leakage_features": [
            "amine_eff", "t_half", "t_90", "des_temp", "wt_loss", "cap_loss", "cycle_n", "heat_ads"
        ],
        "doi_feature_usage": "publication_group_for_split is used only for GroupKFold groups and never as a predictor.",
        "approval_status": "rejected",
        "approval_gate": APPROVAL_GATE,
        "unresolved_evidence": unresolved,
    }


def cohort_fingerprint(frame: pd.DataFrame, features: list[str], target: str, groups: pd.Series) -> str:
    identity = {
        "dataset_sha256": file_sha256(MODELING_DATASET),
        "features": features,
        "target": target,
        "target_count": int(frame[target].count()),
        "rows": int(len(frame)),
        "group_count": int(groups.nunique(dropna=True)),
        "row_hash": hashlib.sha256(
            pd.util.hash_pandas_object(frame[features + [target]], index=False).values.tobytes()
        ).hexdigest(),
    }
    return canonical_hash(identity)


def make_pipeline(model: Any, numeric_features: list[str], categorical_features: list[str]) -> Pipeline:
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    transformer = ColumnTransformer([
        ("numeric", numeric, numeric_features),
        ("categorical", categorical, categorical_features),
    ])
    return Pipeline([("preprocessing", transformer), ("model", model)])


def candidate_models() -> dict[str, Any]:
    models: dict[str, Any] = {
        "DummyRegressor": DummyRegressor(strategy="mean"),
        "Ridge": Ridge(alpha=1.0),
        "RandomForest": RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1, min_samples_leaf=2),
        "SVR": SVR(kernel="rbf", C=1.0, epsilon=0.1),
        "MLP": MLPRegressor(hidden_layer_sizes=(64, 32), random_state=42, max_iter=1000, early_stopping=True),
    }
    if importlib.util.find_spec("xgboost") is not None:
        from xgboost import XGBRegressor
        models["XGBoost"] = XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.05, random_state=42, n_jobs=-1, verbosity=0)
    return models


def applicability_domain(frame: pd.DataFrame, features: list[str]) -> dict[str, Any]:
    numeric_ranges: dict[str, dict[str, float]] = {}
    categorical_values: dict[str, list[str]] = {}
    for feature in features:
        if pd.api.types.is_numeric_dtype(frame[feature]):
            values = frame[feature].dropna()
            numeric_ranges[feature] = {"min": float(values.min()), "max": float(values.max())}
        else:
            categorical_values[feature] = sorted(str(value) for value in frame[feature].dropna().unique())
    return {
        "method": "explicit training-range and observed-category assessment",
        "numeric_ranges": numeric_ranges,
        "categorical_values": categorical_values,
        "warnings": ["Out-of-range or unseen-category rows require warning; applicability is not scientific validity."],
    }


def assess_row_applicability(row: dict[str, Any], domain: dict[str, Any]) -> dict[str, Any]:
    warnings: list[str] = []
    for feature, bounds in domain["numeric_ranges"].items():
        value = row.get(feature)
        if value is None or isinstance(value, bool):
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            warnings.append(f"{feature}: value is not numeric")
            continue
        if number < bounds["min"] or number > bounds["max"]:
            warnings.append(f"{feature}: outside training range")
    for feature, values in domain["categorical_values"].items():
        value = row.get(feature)
        if value is not None and str(value) not in values:
            warnings.append(f"{feature}: category not observed in training")
    return {"in_domain": not warnings, "warnings": warnings}


def evaluate_with_groupkfold(
    frame: pd.DataFrame,
    *,
    features: list[str],
    target: str = TARGET,
    group_column: str = "publication_group_for_split",
    random_seed: int = 42,
    folds: int | None = None,
) -> dict[str, Any]:
    if target not in frame or group_column not in frame or not features:
        raise ValueError("Target, DOI group, and feature columns are required.")
    if "doi" in features or group_column in features:
        raise ValueError("DOI/group variables cannot be predictive features.")
    if set(features).intersection({"amine_eff", "t_half", "t_90", "des_temp", "wt_loss", "cap_loss", "cycle_n", "heat_ads"}):
        raise ValueError("Post-outcome or target-related leakage features are prohibited.")

    subset = frame[features + [target, group_column]].copy()
    subset = subset.replace("-", np.nan)
    subset = subset.replace(r"^\s*$", np.nan, regex=True)
    subset = subset.dropna(subset=[target])
    for feature in features:
        subset[feature] = pd.to_numeric(subset[feature], errors="coerce") if feature not in {"support", "amine1"} else subset[feature].fillna("Unknown").replace("-", "Unknown")

    groups = subset[group_column].astype(str)
    unique_groups = int(groups.nunique())
    if unique_groups < 2:
        raise ValueError("At least two DOI groups are required.")
    folds = min(folds or 5, unique_groups)
    splitter = GroupKFold(n_splits=folds)
    numeric_features = [feature for feature in features if pd.api.types.is_numeric_dtype(subset[feature])]
    categorical_features = [feature for feature in features if feature not in numeric_features]
    domain = applicability_domain(subset, features)

    all_results: dict[str, Any] = {}
    fold_results: dict[str, list[dict[str, Any]]] = {}
    explanations: dict[str, Any] = {}
    models = candidate_models()
    for name, estimator in models.items():
        pipeline = make_pipeline(estimator, numeric_features, categorical_features)
        rows: list[dict[str, Any]] = []
        last_pipeline: Pipeline | None = None
        last_test: pd.DataFrame | None = None
        last_y_test: pd.Series | None = None
        for fold, (train_index, test_index) in enumerate(splitter.split(subset, subset[target], groups), start=1):
            train = subset.iloc[train_index]
            test = subset.iloc[test_index]
            pipeline.fit(train[features], train[target])
            prediction = pipeline.predict(test[features])
            rmse = float(np.sqrt(mean_squared_error(test[target], prediction)))
            rows.append({
                "fold": fold,
                "train_group_count": int(train[group_column].nunique()),
                "test_group_count": int(test[group_column].nunique()),
                "train_row_count": int(len(train)),
                "test_row_count": int(len(test)),
                "r2": float(r2_score(test[target], prediction)),
                "mae": float(mean_absolute_error(test[target], prediction)),
                "rmse": rmse,
            })
            last_pipeline = pipeline
            last_test = test
            last_y_test = test[target]
        metrics = {
            "fold_metrics": rows,
            "mean": {
                key: round(float(np.mean([row[key] for row in rows])), 12)
                for key in ("r2", "mae", "rmse")
            },
            "std": {
                key: round(float(np.std([row[key] for row in rows], ddof=1)), 12) if len(rows) > 1 else 0.0
                for key in ("r2", "mae", "rmse")
            },
        }
        all_results[name] = metrics
        fold_results[name] = rows

        if last_pipeline is not None and last_test is not None and last_y_test is not None:
            try:
                perm = permutation_importance(last_pipeline, last_test[features], last_y_test, n_repeats=10, random_state=random_seed, scoring="neg_mean_absolute_error")
                explanations[name] = {
                    "method": "permutation_importance",
                    "features": [
                        {"feature": feature, "mean_decrease_in_mae": float(perm.importances_mean[index]), "std": float(perm.importances_std[index])}
                        for index, feature in enumerate(features)
                    ],
                    "shap": {"status": "partial" if importlib.util.find_spec("shap") is not None else "not_installed", "note": "SHAP is not presented until a final transformed-estimator check is model-appropriate."},
                    "causality": "not causal",
                }
            except Exception as error:
                explanations[name] = {"method": "unavailable", "reason": str(error), "causality": "not causal"}

    baseline = all_results["DummyRegressor"]
    baseline_mae = baseline["mean"]["mae"]
    comparison = {
        name: {
            "mae_delta_vs_baseline": float(metrics["mean"]["mae"] - baseline_mae),
            "r2": metrics["mean"]["r2"],
            "mae": metrics["mean"]["mae"],
            "rmse": metrics["mean"]["rmse"],
        }
        for name, metrics in all_results.items()
    }
    return {
        "status": "completed",
        "fold_count": folds,
        "fold_metrics": all_results,
        "summary_metrics": {
            name: metrics["mean"] | {"std": metrics["std"]}
            for name, metrics in all_results.items()
        },
        "baseline_comparison": comparison,
        "explainability": explanations,
        "applicability_domain": domain,
        "reproducibility": {
            "random_seed": random_seed,
            "groupkfold": {"n_splits": folds, "group_column": group_column, "primary_strategy": True},
            "preprocessing": "numeric median imputation plus standard scaling; categorical most-frequent imputation plus one-hot encoding inside pipelines",
            "doi_feature_usage": "grouping only",
        },
        "limitations": [
            "This service requires an explicitly approved dataset and target before use as scientific evidence.",
            "Permutation importance is associative and is not causal.",
            "No model is deployed or approved by this evaluation.",
        ],
    }
