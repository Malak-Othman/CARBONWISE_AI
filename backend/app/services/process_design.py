from decimal import Decimal, InvalidOperation
from typing import Any


REQUIRED_GAS_COMPONENTS = ("co2", "n2", "o2", "h2o", "sox", "nox", "particulates")
REQUIRED_GAS_CONDITIONS = (
    "gas_flow_rate",
    "flow_reference_temperature",
    "flow_reference_pressure",
    "operating_temperature",
    "total_pressure",
    "humidity",
)


def _has_value(item: dict[str, Any] | None) -> bool:
    return bool(item and item.get("value") is not None and str(item["value"]).strip())


def gas_stream_validation_warnings(
    components: list[dict[str, Any]],
    conditions: dict[str, Any],
    composition_basis: str,
) -> list[str]:
    warnings: list[str] = []
    component_by_code = {item["component_code"]: item for item in components}
    for code in REQUIRED_GAS_COMPONENTS:
        item = component_by_code.get(code)
        if not _has_value(item):
            warnings.append(f"Missing gas composition value: {code.upper()}.")
        elif not item.get("unit"):
            warnings.append(f"Original unit is unavailable for {code.upper()}.")
        elif not item.get("unit_source"):
            warnings.append(f"Unit source is unavailable for {code.upper()}.")
        if item and item.get("verification_status") in {"unverified", "missing"}:
            warnings.append(f"{code.upper()} is not source-verified.")

    if composition_basis == "unknown":
        warnings.append("Wet/dry composition basis is unavailable.")
    if conditions.get("wet_dry_basis", "unknown") == "unknown":
        warnings.append("Wet/dry basis is unavailable for the gas-stream conditions.")

    for key in REQUIRED_GAS_CONDITIONS:
        item = conditions.get(key)
        if not _has_value(item):
            warnings.append(f"Missing operating input: {key.replace('_', ' ')}.")
        elif not item.get("unit"):
            warnings.append(f"Original unit is unavailable for {key.replace('_', ' ')}.")
        elif not item.get("unit_source"):
            warnings.append(f"Unit source is unavailable for {key.replace('_', ' ')}.")

    total_pressure = conditions.get("total_pressure") or {}
    partial_pressure = conditions.get("co2_partial_pressure") or {}
    if _has_value(partial_pressure) and not _has_value(total_pressure):
        warnings.append("CO2 partial pressure is recorded separately; total pressure is missing.")
    elif _has_value(partial_pressure) and _has_value(total_pressure):
        if total_pressure.get("unit") == partial_pressure.get("unit"):
            try:
                total_value = Decimal(str(total_pressure["value"]))
                partial_value = Decimal(str(partial_pressure["value"]))
            except InvalidOperation:
                warnings.append("Pressure values could not be compared from their stored text.")
            else:
                if partial_value > total_value:
                    warnings.append(
                        "CO2 partial pressure exceeds total pressure in the same recorded unit."
                    )
        else:
            warnings.append(
                "CO2 partial pressure and total pressure use different or unavailable units; "
                "they were not compared."
            )
    return warnings


def literature_case_validation_warnings(
    parameters: list[dict[str, Any]],
    doi: str | None,
    source_url: str | None,
    full_citation: str | None,
) -> list[str]:
    warnings: list[str] = []
    if not parameters:
        warnings.append("No literature parameter records have been entered.")
    if not (doi or source_url):
        warnings.append("DOI/URL is unavailable.")
    if not full_citation:
        warnings.append("Full citation is unavailable.")
    for index, parameter in enumerate(parameters):
        label = parameter.get("parameter_name") or f"parameter {index + 1}"
        if parameter.get("value") is None:
            warnings.append(f"Value is unavailable for {label}.")
        if not parameter.get("unit"):
            warnings.append(f"Original unit is unavailable for {label}.")
        if parameter.get("verification_status") not in {"verified", "partially_verified"}:
            warnings.append(f"Source verification remains unresolved for {label}.")
    return warnings


def scenario_completeness_report(
    *,
    source_id: Any,
    gas_stream: Any,
    reference_case: Any,
    configuration_id: Any,
    material_id: Any,
    technology_code: str,
) -> dict[str, Any]:
    missing: list[str] = []
    warnings = [
        "No mass/energy balance, emissions, capture performance, optimization, or economic "
        "calculation was performed."
    ]
    if source_id is None:
        missing.append("emission_source")
    if gas_stream is None and reference_case is None:
        missing.append("gas_stream_or_literature_reference_case")
    if gas_stream is not None:
        stream_warnings = gas_stream_validation_warnings(
            gas_stream.components,
            gas_stream.conditions,
            gas_stream.composition_basis,
        )
        missing.extend(
            warning.removeprefix("Missing gas composition value: ").rstrip(".").casefold()
            for warning in stream_warnings
            if warning.startswith("Missing gas composition value:")
        )
        missing.extend(
            warning.removeprefix("Missing operating input: ").rstrip(".").replace(" ", "_")
            for warning in stream_warnings
            if warning.startswith("Missing operating input:")
        )
        warnings.extend(stream_warnings)
    if reference_case is not None:
        warnings.extend(
            literature_case_validation_warnings(
                reference_case.parameters,
                reference_case.doi,
                reference_case.source_url,
                reference_case.full_citation,
            )
        )
    if configuration_id is None:
        missing.append("process_configuration")
    if material_id is None:
        missing.append("material_record")
    if not technology_code:
        missing.append("capture_technology")
    return {
        "completeness": "incomplete" if missing else "inputs_recorded",
        "missing_inputs": sorted(set(missing)),
        "warnings": list(dict.fromkeys(warnings)),
        "scientific_verification": "not_assessed",
    }
