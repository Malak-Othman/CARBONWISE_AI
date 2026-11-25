from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from backend.app.models.ml import ModelRegistryEntry

PREDICTIVE_SERVING_ENABLED = False
PREDICTION_BLOCK_REASON = (
    "Predictive modeling is not approved pending source verification and target definition. "
    "No approved inference provider is enabled."
)


@dataclass(frozen=True)
class PredictionOutput:
    value: float
    output_unit: str
    uncertainty: Mapping[str, object]
    applicability_domain: Mapping[str, object]
    warnings: tuple[str, ...]


class PredictionProvider(Protocol):
    def predict(
        self,
        *,
        model: ModelRegistryEntry,
        feature_inputs: Mapping[str, object],
        input_units: Mapping[str, str | None],
    ) -> PredictionOutput: ...


@dataclass(frozen=True)
class ApplicabilityDomainResult:
    applicable: bool
    warnings: tuple[str, ...]
    metadata: Mapping[str, object]


class ApplicabilityDomainChecker(Protocol):
    def check(
        self,
        *,
        model: ModelRegistryEntry,
        feature_inputs: Mapping[str, object],
    ) -> ApplicabilityDomainResult: ...


class UncertaintyEstimator(Protocol):
    def estimate(
        self,
        *,
        model: ModelRegistryEntry,
        feature_inputs: Mapping[str, object],
        prediction_value: float,
    ) -> Mapping[str, object]: ...


def get_prediction_provider() -> PredictionProvider | None:
    if not PREDICTIVE_SERVING_ENABLED:
        return None
    return None
