import hashlib
import json
import math
import random
from decimal import Decimal
from typing import Any
from copy import deepcopy

from backend.app.services.engineering import calculate_engineering
from backend.app.services.units import capacity_to_mol_per_kg


PREDICTIVE_MODEL_STATUS = "NOT APPROVED FOR PREDICTIVE MODELING PENDING SOURCE VERIFICATION AND TARGET DEFINITION"


def input_hash(value: dict[str, Any]) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, str):
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except ValueError:
            return None
    return None


def normalize_unit(unit: Any) -> str:
    return str(unit or "").strip().casefold().replace("_", " ").replace("-", " ")


def rank_adsorbents(candidates: list[dict[str, Any]], weights: dict[str, float]) -> dict[str, Any]:
    prepared: list[dict[str, Any]] = []
    for candidate in candidates:
        properties = candidate.get("properties", {})
        evidence = candidate.get("evidence", {})
        if not isinstance(properties, dict):
            properties = {}
        if not isinstance(evidence, dict):
            evidence = {}

        adsorption = _number(properties.get("adsorption_capacity"))
        regeneration = _number(properties.get("regeneration_capacity"))
        adsorption_unit = properties.get("adsorption_capacity_unit")
        regeneration_unit = properties.get("regeneration_capacity_unit")
        working = None
        compatibility = []
        missing = []
        if adsorption is None or adsorption < 0:
            missing.append("adsorption_capacity")
        if regeneration is None or regeneration < 0:
            missing.append("regeneration_capacity")
        adsorption_canonical = None
        regeneration_canonical = None
        if adsorption is not None and adsorption >= 0:
            adsorption_canonical, adsorption_error = capacity_to_mol_per_kg(
                adsorption, str(adsorption_unit) if adsorption_unit is not None else None
            )
            if adsorption_error:
                missing.append("adsorption_capacity.unit")
                compatibility.append(f"Unsupported adsorption capacity unit: {adsorption_unit or 'missing'}")
        if regeneration is not None and regeneration >= 0:
            regeneration_canonical, regeneration_error = capacity_to_mol_per_kg(
                regeneration, str(regeneration_unit) if regeneration_unit is not None else None
            )
            if regeneration_error:
                missing.append("regeneration_capacity.unit")
                compatibility.append(f"Unsupported regeneration capacity unit: {regeneration_unit or 'missing'}")
        if adsorption_canonical is not None and regeneration_canonical is not None:
            if adsorption_canonical <= 0:
                compatibility.append("Adsorption capacity must be positive.")
            elif regeneration_canonical > adsorption_canonical:
                compatibility.append("Regeneration capacity exceeds adsorption capacity.")
            else:
                working = float(adsorption_canonical - regeneration_canonical)
        elif adsorption is not None and regeneration is not None:
            if not adsorption_unit or not regeneration_unit:
                missing.extend(["adsorption_capacity_unit", "regeneration_capacity_unit"])

        temperature = properties.get("temperature_c")
        pressure = properties.get("pressure_bar")
        if temperature is None:
            missing.append("temperature_c")
        if pressure is None:
            missing.append("pressure_bar")

        for field in ("adsorption_source", "regeneration_source", "temperature_pressure_source"):
            if not evidence.get(field):
                missing.append(field)

        evidence_score = 0.0
        evidence_count = sum(1 for key in ("adsorption_source", "regeneration_source", "temperature_pressure_source") if evidence.get(key))
        evidence_status = evidence.get("review_status", "unreviewed")
        evidence_score = evidence_count / 3.0
        if evidence_status == "approved":
            evidence_score = evidence_score
        elif evidence_status == "pending":
            evidence_score *= 0.5
        else:
            evidence_score *= 0.25

        required_fields = ["adsorption_capacity", "regeneration_capacity", "temperature_c", "pressure_bar"]
        completeness = (len(required_fields) - sum(1 for field in required_fields if properties.get(field) is None)) / len(required_fields)
        prepared.append({
            "id": candidate["id"],
            "name": candidate["name"],
            "amine": candidate.get("amine"),
            "support": candidate.get("support"),
            "adsorption_mol_per_kg": float(adsorption_canonical) if adsorption_canonical is not None else None,
            "working_capacity": working,
            "working_capacity_unit": "mol/kg" if working is not None else None,
            "regeneration_ratio": (
                working / float(adsorption_canonical)
                if working is not None and adsorption_canonical is not None and adsorption_canonical > 0
                else None
            ),
            "compatibility_warnings": compatibility,
            "missing_data": sorted(set(missing)),
            "evidence_score": round(evidence_score, 6),
            "completeness_score": round(completeness, 6),
            "condition": {"temperature_c": temperature, "pressure_bar": pressure},
        })

    def rank_score(values: list[float | None]) -> dict[int, float]:
        valid = [(index, value) for index, value in enumerate(values) if value is not None]
        if not valid:
            return {}
        valid.sort(key=lambda item: item[1])
        result: dict[int, float] = {}
        position = 0
        while position < len(valid):
            tied_value = valid[position][1]
            end = position
            while end + 1 < len(valid) and valid[end + 1][1] == tied_value:
                end += 1
            rank = (
                (position + end) / (2 * (len(valid) - 1))
                if len(valid) > 1
                else 1.0
            )
            for index, _ in valid[position:end + 1]:
                result[index] = rank
            position = end + 1
        return result

    adsorption_scores = rank_score([row["adsorption_mol_per_kg"] for row in prepared])
    working_scores = rank_score([row["working_capacity"] for row in prepared])
    regeneration_scores = rank_score([row["regeneration_ratio"] for row in prepared])
    ranked: list[dict[str, Any]] = []
    for index, row in enumerate(prepared):
        scorable = not row["compatibility_warnings"] and not row["missing_data"]
        if scorable:
            score = (
                weights["working_capacity"] * working_scores.get(index, 0.0)
                + weights["adsorption"] * adsorption_scores.get(index, 0.0)
                + weights["regeneration"] * regeneration_scores.get(index, 0.0)
                + weights["evidence"] * row["evidence_score"]
                + weights["completeness"] * row["completeness_score"]
            )
        else:
            score = 0.0
        ranked.append({
            **row,
            "score": round(score, 6),
            "scoring_method": "Cross-candidate rank fractions plus fixed evidence/completeness scores",
        })

    ranked.sort(key=lambda row: (-row["score"], row["name"].casefold()))
    return {
        "method": "Canonical capacity conversion (mol/kg) followed by cross-candidate rank fractions",
        "weights": weights,
        "ranking": ranked,
        "limitations": [
            "The ranking is descriptive only and not an engineering or investment recommendation.",
            "Candidates with incompatible units receive no ranking score.",
            "No laboratory, pilot, industrial, or regeneration compatibility claim is inferred.",
            "Evidence review status and missing data are not silently substituted.",
        ],
    }


def optimize(payload: dict[str, Any]) -> dict[str, Any]:
    snapshot = payload
    approval = payload.get("scientific_approval", {})
    required = [
        "validated_process_model",
        "approved_objective",
        "verified_decision_bounds",
        "approved_constraints",
        "validation_domain",
    ]
    missing = [key for key in required if approval.get(key) is not True]
    if missing:
        return {
            "status": "blocked",
            "input_hash": input_hash(snapshot),
            "method": {
                "framework": "SciPy-compatible constrained optimization interface",
                "algorithms": ["SLSQP", "differential_evolution"],
                "version": "mp8-opt-1.0",
            },
            "results": {},
            "missing_inputs": [f"scientific_approval.{key}" for key in missing],
            "warnings": [
                "Optimization is blocked until the scientific approval gate is satisfied.",
                PREDICTIVE_MODEL_STATUS,
            ],
        }
    return {
        "status": "blocked",
        "input_hash": input_hash(snapshot),
        "method": {"framework": "Approved-input validation", "version": "mp8-opt-1.0"},
        "results": {},
        "missing_inputs": ["approved_source_data_and_executable_verified_process_correlation"],
        "warnings": ["Approval alone does not supply a source-verified process correlation or executable model."],
    }


def optimize_process(
    payload: dict[str, Any],
    scenario_snapshot: dict[str, Any],
    trusted_evidence: dict[str, Any] | None = None,
    reviewer_id: Any | None = None,
) -> dict[str, Any]:
    trusted_evidence = trusted_evidence or {"trusted": False, "reason": "No trusted scientific-review evidence was supplied."}
    if not trusted_evidence.get("trusted") or reviewer_id is None:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": ["trusted_scientific_approval"],
            "warnings": [
                "Optimization is blocked because Boolean flags are not trusted scientific approval.",
                str(trusted_evidence.get("reason") or "No approved engineering design-basis evidence is available."),
            ],
        }
    baseline = calculate_engineering("process_run", scenario_snapshot)
    if baseline["status"] != "ready":
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": [f"process_model.{item}" for item in baseline["missing_inputs"]],
            "warnings": ["The baseline steady-state process model does not validate; optimization is blocked."],
        }

    variables = payload.get("decision_variables", {})
    if not isinstance(variables, dict) or not variables:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": ["decision_variables"],
            "warnings": ["At least one supported steady-state decision variable is required."],
        }

    supported = {"co2_capture_fraction", "gas_flow_rate"}
    unsupported = sorted(set(variables) - supported)
    if unsupported:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": [f"decision_variables.{key}.unsupported" for key in unsupported],
            "warnings": ["Unsupported variables are blocked because the current engineering model cannot calculate their effect.", "Temperature, pressure, inventory, and cycle duration are exposed only with validated correlations."],
        }

    bounds: list[tuple[float, float]] = []
    names: list[str] = []
    initial: list[float] = []
    for name, specification in variables.items():
        if not isinstance(specification, dict):
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {},
                "missing_inputs": [f"decision_variables.{name}"],
                "warnings": ["Each decision variable requires lower and upper bounds."],
            }
        lower = _number(specification.get("lower"))
        upper = _number(specification.get("upper"))
        initial_value = _number(specification.get("initial"))
        if lower is None or upper is None or lower > upper:
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {},
                "missing_inputs": [f"decision_variables.{name}.lower/upper"],
                "warnings": ["Decision-variable bounds must be finite and lower <= upper."],
            }
        if lower < 0:
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {},
                "missing_inputs": [f"decision_variables.{name}.physical_bounds"],
                "warnings": ["Physical decision variables require non-negative bounds."],
            }
        if name == "co2_capture_fraction" and upper > 1:
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {},
                "missing_inputs": ["decision_variables.co2_capture_fraction.upper"],
                "warnings": ["CO2 capture fraction cannot exceed 1."],
            }
        names.append(name)
        bounds.append((lower, upper))
        initial.append(initial_value if initial_value is not None and lower <= initial_value <= upper else (lower + upper) / 2.0)

    objective = payload["objective"]
    if objective not in {"maximize_co2_capture", "maximize_co2_recovery", "minimize_energy"}:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": [f"objective.{objective}.verified_correlation"],
            "warnings": ["Only maximum capture/recovery and explicit sensible-energy objectives are executable in this steady-state model."],
        }

    def modified_snapshot(values: list[float]) -> dict[str, Any]:
        candidate = deepcopy(scenario_snapshot)
        for name, value in zip(names, values):
            if name == "co2_capture_fraction":
                analysis = candidate.setdefault("analysis_inputs", {})
                if not isinstance(analysis, dict):
                    analysis = {}
                    candidate["analysis_inputs"] = analysis
                candidate.setdefault("operating_overrides", {})["co2_capture_fraction"] = {
                    "value": str(value),
                    "unit": "fraction",
                }
            elif name == "gas_flow_rate":
                gas_stream = candidate.setdefault("gas_stream", {})
                conditions = gas_stream.setdefault("conditions", {})
                conditions["gas_flow_rate"] = {"value": str(value), "unit": "kg/s"}
        return candidate

    def objective_value(values: list[float]) -> float:
        candidate = modified_snapshot(values)
        if objective == "minimize_energy":
            energy = calculate_engineering("energy_balance", candidate)
            if energy["status"] != "ready":
                return 1e30
            duty = _number(energy["results"]["total_sensible_heat_duty_kw"])
            return duty if duty is not None and math.isfinite(duty) and duty >= 0 else 1e30
        result = calculate_engineering("co2_capture", candidate)
        if result["status"] != "ready":
            return 1e30
        captured = _number(result["results"]["captured_co2_mass_flow_kg_s"])
        inlet = _number(result["results"]["inlet_co2_mass_flow_kg_s"])
        if captured is None or inlet is None or inlet <= 0:
            return 1e30
        if objective == "maximize_co2_capture":
            return -captured
        recovery = captured / inlet
        if not math.isfinite(recovery):
            return 1e30
        return -recovery

    constraint_definitions = payload.get("constraints", [])
    if not isinstance(constraint_definitions, list):
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": ["constraints.invalid_type"],
            "warnings": ["Constraints must be supplied as a list."],
        }
    constraint_messages: list[dict[str, Any]] = []
    scipy_constraints = []
    try:
        from scipy.optimize import minimize
    except Exception:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": ["scipy.dependency"],
            "warnings": ["SciPy is unavailable; no optimization was executed."],
        }

    for constraint in constraint_definitions:
        if not isinstance(constraint, dict):
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {},
                "missing_inputs": ["constraints.invalid_entry"],
                "warnings": ["Every constraint must be a structured object."],
            }
        name = constraint.get("variable")
        if name not in names:
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {"constraint_checks": [{"constraint": constraint, "status": "blocked", "reason": "Variable is not in the executable decision-variable set."}]},
                "missing_inputs": [f"constraints.{name}.unsupported"],
                "warnings": ["Unsupported constraints must block optimization; no constraint was ignored."],
            }
        limit = _number(constraint.get("value"))
        operator = constraint.get("operator")
        if limit is None or operator not in {"le", "ge", "eq"}:
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {"constraint_checks": [{"constraint": constraint, "status": "blocked", "reason": "Finite limit and le/ge/eq operator are required."}]},
                "missing_inputs": [f"constraints.{name}.invalid"],
                "warnings": ["Invalid constraints must block optimization; no constraint was ignored."],
            }
        index = names.index(name)
        if operator == "le":
            scipy_constraints.append({"type": "ineq", "fun": lambda values, i=index, v=limit: v - values[i]})
        elif operator == "ge":
            scipy_constraints.append({"type": "ineq", "fun": lambda values, i=index, v=limit: values[i] - v})
        else:
            scipy_constraints.append({"type": "eq", "fun": lambda values, i=index, v=limit: values[i] - v})
        constraint_messages.append({"constraint": constraint, "status": "defined", "reason": "Constraint supplied to SciPy."})

    baseline_values: dict[str, float] = {}
    for name in names:
        if name == "co2_capture_fraction":
            capture_input = scenario_snapshot.get("operating_overrides", {}).get("co2_capture_fraction")
            baseline_value = _number(capture_input.get("value")) if isinstance(capture_input, dict) else None
        else:
            flow_input = (
                scenario_snapshot.get("gas_stream", {})
                .get("conditions", {})
                .get("gas_flow_rate")
            )
            baseline_value = _number(flow_input.get("value")) if isinstance(flow_input, dict) else None
            if baseline_value is not None and isinstance(flow_input, dict):
                flow_unit = normalize_unit(flow_input.get("unit"))
                if flow_unit == "kg/h":
                    baseline_value /= 3600.0
        if baseline_value is None or not math.isfinite(baseline_value):
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                "results": {},
                "missing_inputs": [f"baseline.{name}.valid_value"],
                "warnings": ["The baseline process point could not provide a finite value for every decision variable."],
            }
        baseline_values[name] = baseline_value

    for point_name, point_values in (("baseline", baseline_values), ("initial", dict(zip(names, initial)))):
        for name, value in point_values.items():
            index = names.index(name)
            lower, upper = bounds[index]
            if value < lower - 1e-7 or value > upper + 1e-7:
                return {
                    "status": "blocked",
                    "input_hash": input_hash(payload),
                    "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                    "results": {"constraint_checks": [{"point": point_name, "variable": name, "status": "violated", "final_value": value, "bounds": [lower, upper]}]},
                    "missing_inputs": [f"{point_name}.outside_decision_bounds"],
                    "warnings": [f"The {point_name} point is outside validated decision-variable bounds."],
                }
        for constraint in constraint_definitions:
            name = constraint["variable"]
            value = point_values[name]
            limit = _number(constraint["value"])
            operator = constraint["operator"]
            violated = (
                (operator == "le" and value > limit + 1e-7)
                or (operator == "ge" and value < limit - 1e-7)
                or (operator == "eq" and abs(value - limit) > 1e-7)
            )
            if violated:
                return {
                    "status": "blocked",
                    "input_hash": input_hash(payload),
                    "method": {"framework": "SciPy SLSQP", "version": "phase3-opt-1.0"},
                    "results": {"constraint_checks": [{"point": point_name, "constraint": constraint, "status": "violated", "final_value": value}]},
                    "missing_inputs": [f"{point_name}.constraint_violation"],
                    "warnings": [f"The {point_name} process point violates an evaluated constraint."],
                }

    optimized = minimize(objective_value, initial, method="SLSQP", bounds=bounds, constraints=scipy_constraints, options={"ftol": 1e-9, "maxiter": 500, "disp": False})
    if not all(math.isfinite(float(value)) for value in optimized.x) or not math.isfinite(float(optimized.fun)):
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "algorithm": "SLSQP", "version": "phase3-opt-1.0"},
            "results": {"solver_status": optimized.message},
            "missing_inputs": ["solver.non_finite_result"],
            "warnings": ["The solver produced a non-finite result and it was rejected."],
        }
    if not optimized.success:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "algorithm": "SLSQP", "version": "phase3-opt-1.0"},
            "results": {"solver_status": optimized.message, "constraint_checks": constraint_messages},
            "missing_inputs": ["feasible_solution"],
            "warnings": ["The optimizer did not find a feasible solution; no optimality claim is made."],
        }

    baseline_result = calculate_engineering("co2_capture", scenario_snapshot)
    initial_snapshot = modified_snapshot(initial)
    initial_result = calculate_engineering("co2_capture", initial_snapshot)
    optimized_snapshot = modified_snapshot(optimized.x.tolist())
    optimized_result = calculate_engineering("co2_capture", optimized_snapshot)
    if (
        optimized_result["status"] != "ready"
        or baseline_result["status"] != "ready"
        or initial_result["status"] != "ready"
    ):
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "algorithm": "SLSQP", "version": "phase3-opt-1.0"},
            "results": {},
            "missing_inputs": ["baseline_and_optimized_model_validation"],
            "warnings": ["Baseline or optimized candidate failed engineering validation."],
        }

    final_values = {name: float(value) for name, value in zip(names, optimized.x.tolist())}
    violated: list[dict[str, Any]] = []
    for constraint in constraint_definitions:
        name = constraint["variable"]
        value = final_values[name]
        limit = _number(constraint["value"])
        operator = constraint["operator"]
        violation = None
        if operator == "le" and value > limit + 1e-7:
            violation = value - limit
        elif operator == "ge" and value < limit - 1e-7:
            violation = limit - value
        elif operator == "eq" and abs(value - limit) > 1e-7:
            violation = value - limit
        check = {
            "constraint": constraint,
            "status": "violated" if violation is not None else "feasible",
            "final_value": value,
            "violation": violation,
        }
        constraint_messages.append(check)
        if violation is not None:
            violated.append(check)
    if violated:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"framework": "SciPy SLSQP", "algorithm": "SLSQP", "version": "phase3-opt-1.0"},
            "results": {
                "decision_variables": final_values,
                "constraint_checks": constraint_messages,
            },
            "missing_inputs": ["constraint_violations"],
            "warnings": ["The final solution violates one or more evaluated constraints."],
        }

    captured_baseline = _number(baseline_result["results"]["captured_co2_mass_flow_kg_s"])
    captured_initial = _number(initial_result["results"]["captured_co2_mass_flow_kg_s"])
    captured_optimized = _number(optimized_result["results"]["captured_co2_mass_flow_kg_s"])
    inlet_baseline = _number(baseline_result["results"]["inlet_co2_mass_flow_kg_s"])
    inlet_initial = _number(initial_result["results"]["inlet_co2_mass_flow_kg_s"])
    inlet_optimized = _number(optimized_result["results"]["inlet_co2_mass_flow_kg_s"])
    objective_baseline = (
        captured_baseline
        if objective == "maximize_co2_capture"
        else (
            (captured_baseline / inlet_baseline if inlet_baseline and inlet_baseline > 0 else None)
            if objective == "maximize_co2_recovery"
            else (lambda energy: _number(energy["results"].get("total_sensible_heat_duty_kw")) if energy["status"] == "ready" else None)(
                calculate_engineering("energy_balance", scenario_snapshot)
            )
        )
    )
    objective_initial = (
        captured_initial
        if objective == "maximize_co2_capture"
        else (
            (captured_initial / inlet_initial if inlet_initial and inlet_initial > 0 else None)
            if objective == "maximize_co2_recovery"
            else (lambda energy: _number(energy["results"].get("total_sensible_heat_duty_kw")) if energy["status"] == "ready" else None)(
                calculate_engineering("energy_balance", initial_snapshot)
            )
        )
    )
    objective_optimized = (
        captured_optimized
        if objective == "maximize_co2_capture"
        else (
            (captured_optimized / inlet_optimized if inlet_optimized and inlet_optimized > 0 else None)
            if objective == "maximize_co2_recovery"
            else (lambda energy: _number(energy["results"].get("total_sensible_heat_duty_kw")) if energy["status"] == "ready" else None)(
                calculate_engineering("energy_balance", optimized_snapshot)
            )
        )
    )

    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "framework": "SciPy SLSQP",
            "algorithm": "SLSQP",
            "objective": objective,
            "global_optimality_claim": False,
            "solver_settings": {"ftol": 1e-9, "maxiter": 500},
            "starting_point": {name: float(value) for name, value in zip(names, initial)},
            "bounds": {name: [float(lower), float(upper)] for name, (lower, upper) in zip(names, bounds)},
            "version": "phase3-opt-1.0",
        },
        "results": {
            "decision_variables": {name: float(value) for name, value in zip(names, optimized.x.tolist())},
            "optimized_capture": optimized_result["results"],
            "baseline_capture": baseline_result["results"],
            "initial_candidate_capture": initial_result["results"],
            "baseline_objective": objective_baseline,
            "initial_objective": objective_initial,
            "optimized_objective": objective_optimized,
            "objective_improvement": (
                objective_optimized - objective_baseline
                if objective_optimized is not None and objective_baseline is not None
                else None
            ),
            "constraint_checks": constraint_messages,
            "solver_status": optimized.message,
            "solver_success": bool(optimized.success),
        },
        "missing_inputs": [],
        "warnings": ["Local constrained optimization only; no global optimality or validated operating-condition claim."],
    }


def pareto_process_analysis(
    payload: dict[str, Any],
    scenario_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    snapshot = deepcopy(scenario_snapshot or {})
    if not snapshot:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "Pareto grid", "version": "phase-final-pareto-1.0"},
            "results": {},
            "missing_inputs": ["scenario_id"],
            "warnings": ["A project-owned scenario is required."],
        }
    capture_low = _number(payload.get("capture_fraction_low"))
    capture_high = _number(payload.get("capture_fraction_high"))
    flow_low = _number(payload.get("flow_scale_low"))
    flow_high = _number(payload.get("flow_scale_high"))
    grid_size = payload.get("grid_size", 11)
    if capture_low is None or capture_high is None or not 0 <= capture_low <= capture_high <= 1:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "Pareto grid", "version": "phase-final-pareto-1.0"},
            "results": {},
            "missing_inputs": ["capture_fraction_low/high"],
            "warnings": ["Capture fraction bounds must be finite and in [0,1]."],
        }
    if flow_low is None or flow_high is None or flow_low <= 0 or flow_low > flow_high:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "Pareto grid", "version": "phase-final-pareto-1.0"},
            "results": {},
            "missing_inputs": ["flow_scale_low/high"],
            "warnings": ["Flow scale bounds must be positive and ordered."],
        }
    if not isinstance(grid_size, int) or isinstance(grid_size, bool) or grid_size < 2 or grid_size > 25:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "Pareto grid", "version": "phase-final-pareto-1.0"},
            "results": {},
            "missing_inputs": ["grid_size"],
            "warnings": ["Grid size must be an integer from 2 to 25."],
        }

    baseline_flow = snapshot.get("gas_stream", {}).get("conditions", {}).get("gas_flow_rate")
    baseline_flow_value = _number(baseline_flow.get("value")) if isinstance(baseline_flow, dict) else None
    baseline_flow_unit = str(baseline_flow.get("unit") or "").strip().lower() if isinstance(baseline_flow, dict) else ""
    if baseline_flow_value is None or baseline_flow_value <= 0 or baseline_flow_unit not in {"kg/s", "kg/h", "kg/min", "t/h"}:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "Pareto grid", "version": "phase-final-pareto-1.0"},
            "results": {},
            "missing_inputs": ["baseline_gas_flow_rate.value/unit"],
            "warnings": ["A positive supported baseline gas flow is required."],
        }
    baseline_kg_s = baseline_flow_value
    if baseline_flow_unit == "kg/h":
        baseline_kg_s /= 3600.0
    elif baseline_flow_unit == "kg/min":
        baseline_kg_s /= 60.0
    elif baseline_flow_unit == "t/h":
        baseline_kg_s = baseline_kg_s * 1000.0 / 3600.0

    candidates: list[dict[str, Any]] = []
    infeasible_count = 0
    for capture_index in range(grid_size):
        capture_fraction = capture_low + (capture_high - capture_low) * capture_index / (grid_size - 1)
        for flow_index in range(grid_size):
            flow_scale = flow_low + (flow_high - flow_low) * flow_index / (grid_size - 1)
            candidate = deepcopy(snapshot)
            candidate.setdefault("operating_overrides", {})["co2_capture_fraction"] = {
                "value": str(capture_fraction),
                "unit": "fraction",
            }
            candidate.setdefault("gas_stream", {}).setdefault("conditions", {})["gas_flow_rate"] = {
                "value": str(baseline_kg_s * flow_scale),
                "unit": "kg/s",
            }
            capture = calculate_engineering("co2_capture", candidate)
            energy = calculate_engineering("energy_balance", candidate)
            if capture["status"] != "ready":
                infeasible_count += 1
                continue
            captured = _number(capture["results"]["captured_co2_mass_flow_kg_s"])
            duty = _number(energy["results"]["total_sensible_heat_duty_kw"]) if energy["status"] == "ready" else None
            if captured is None or not math.isfinite(captured):
                infeasible_count += 1
                continue
            candidates.append({
                "capture_fraction": capture_fraction,
                "flow_scale": flow_scale,
                "captured_co2_kg_s": captured,
                "energy_duty_kw": duty,
                "captured_co2_tonne_h": captured * 3.6,
                "status": "ready" if duty is not None else "capture_ready_energy_blocked",
            })

    pareto: list[dict[str, Any]] = []
    for candidate in candidates:
        dominated = False
        if candidate["energy_duty_kw"] is None:
            continue
        for other in candidates:
            if other["energy_duty_kw"] is None:
                continue
            if (
                other["captured_co2_kg_s"] >= candidate["captured_co2_kg_s"]
                and other["energy_duty_kw"] <= candidate["energy_duty_kw"]
                and (
                    other["captured_co2_kg_s"] > candidate["captured_co2_kg_s"]
                    or other["energy_duty_kw"] < candidate["energy_duty_kw"]
                )
            ):
                dominated = True
                break
        if not dominated:
            pareto.append(candidate)

    if not candidates:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "Pareto grid", "version": "phase-final-pareto-1.0"},
            "results": {"infeasible_count": infeasible_count},
            "missing_inputs": ["process_model.feasible_candidates"],
            "warnings": ["No candidate could be evaluated by the process model."],
        }
    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {
            "type": "capture-versus-sensible-energy Pareto grid",
            "objectives": ["maximize captured CO2 kg/s", "minimize energy duty kW"],
            "global_optimality_claim": False,
            "version": "phase-final-pareto-1.0",
        },
        "results": {
            "candidate_count": len(candidates),
            "infeasible_count": infeasible_count,
            "pareto_count": len(pareto),
            "pareto_front": pareto,
            "candidates": candidates,
        },
        "missing_inputs": [],
        "warnings": [
            "Pareto points are not globally optimal and are limited to the configured grid.",
            "Energy duty is included only when an explicit energy balance is ready.",
        ],
    }


def sensitivity(
    payload: dict[str, Any],
    scenario_snapshot: dict[str, Any] | None = None,
    trusted_evidence: dict[str, Any] | None = None,
    reviewer_id: Any | None = None,
) -> dict[str, Any]:
    run_type = payload["run_type"]
    base = payload["base_inputs"]
    missing = [key for key, value in base.items() if not isinstance(value, (int, float)) or isinstance(value, bool)]
    if run_type == "one_at_a_time":
        if not scenario_snapshot:
            return blocked_uncertainty(payload, ["scenario_id"], "OAT requires a project-owned process scenario with an executable process model.")
        perturbations = payload["perturbations"]
        missing.extend(key for key in base if key not in perturbations)
        supported = {"co2_capture_fraction", "gas_flow_rate"}
        unsupported = sorted(set(base) - supported)
        if unsupported:
            missing.extend([f"{key}.unsupported_process_variable" for key in unsupported])
        if missing:
            return blocked_uncertainty(payload, sorted(set(missing)), "OAT requires numeric supported process inputs and explicit perturbations.")
        baseline = calculate_engineering("co2_capture", scenario_snapshot)
        if baseline["status"] != "ready":
            return blocked_uncertainty(payload, baseline["missing_inputs"], "The baseline process model is not executable.")
        rows = []
        for key, value in base.items():
            perturbation = perturbations[key]
            if isinstance(perturbation, (int, float)) and not isinstance(perturbation, bool):
                delta = abs(float(perturbation))
                low, high = float(value) - delta, float(value) + delta
                points = [low, float(value), high]
            elif isinstance(perturbation, dict):
                low = _number(perturbation.get("low"))
                high = _number(perturbation.get("high"))
                if low is None or high is None or low > high:
                    missing.append(f"{key}.low/high")
                    continue
                raw_points = perturbation.get("points")
                points = (
                    [float(point) for point in raw_points if isinstance(point, (int, float)) and not isinstance(point, bool)]
                    if isinstance(raw_points, list)
                    else [low, float(value), high]
                )
                if not points:
                    missing.append(f"{key}.points")
                    continue
            else:
                missing.append(f"{key}.perturbation")
                continue
            evaluations = []
            failed_count = 0
            for point in points:
                candidate = deepcopy(scenario_snapshot)
                if key == "co2_capture_fraction":
                    if point < 0 or point > 1:
                        failed_count += 1
                        evaluations.append({"input": point, "status": "rejected", "reason": "Capture fraction must be within [0,1]."})
                        continue
                    candidate.setdefault("operating_overrides", {})["co2_capture_fraction"] = {"value": str(point), "unit": "fraction"}
                elif key == "gas_flow_rate":
                    if point <= 0:
                        failed_count += 1
                        evaluations.append({"input": point, "status": "rejected", "reason": "Gas flow rate must be positive."})
                        continue
                    candidate.setdefault("gas_stream", {}).setdefault("conditions", {})["gas_flow_rate"] = {"value": str(point), "unit": "kg/s"}
                result = calculate_engineering("co2_capture", candidate)
                if result["status"] != "ready":
                    failed_count += 1
                    evaluations.append({"input": point, "status": "failed", "missing_inputs": result["missing_inputs"]})
                    continue
                captured = _number(result["results"]["captured_co2_mass_flow_kg_s"])
                inlet = _number(result["results"]["inlet_co2_mass_flow_kg_s"])
                evaluations.append({
                    "input": point,
                    "status": "ready",
                    "captured_co2_mass_flow_kg_s": captured,
                    "inlet_co2_mass_flow_kg_s": inlet,
                    "recovery_fraction": (captured / inlet if captured is not None and inlet is not None and inlet > 0 else None),
                })
            rows.append({
                "parameter": key,
                "base": value,
                "low": low,
                "high": high,
                "unit": "fraction" if key == "co2_capture_fraction" else "kg/s",
                "source": "explicit perturbation supplied by user",
                "classification": "engineering_assumption",
                "baseline_output": {
                    "captured_co2_mass_flow_kg_s": _number(baseline["results"]["captured_co2_mass_flow_kg_s"]),
                    "inlet_co2_mass_flow_kg_s": _number(baseline["results"]["inlet_co2_mass_flow_kg_s"]),
                },
                "evaluations": evaluations,
                "failed_evaluation_count": failed_count,
            })
        if missing:
            return blocked_uncertainty(payload, sorted(set(missing)), "Perturbations must be numeric.")
        failed_evaluation_count = sum(row["failed_evaluation_count"] for row in rows)
        if failed_evaluation_count > 0:
            return {
                "status": "blocked",
                "input_hash": input_hash(payload),
                "method": {"type": "one-at-a-time", "version": "mp8-uncertainty-1.0"},
                "results": {"parameters": rows, "failed_evaluation_count": failed_evaluation_count},
                "missing_inputs": ["process_output.failed_evaluations"],
                "warnings": ["At least one OAT perturbation could not be evaluated by the process model."],
            }
        return {
            "status": "ready",
            "input_hash": input_hash(payload),
            "method": {"type": "one-at-a-time", "version": "mp8-uncertainty-1.0"},
            "results": {"parameters": rows},
            "missing_inputs": [],
            "warnings": ["OAT perturbations are not measurement uncertainty unless sources and distributions are supplied."],
        }

    trusted_evidence = trusted_evidence or {"trusted": False}
    if not trusted_evidence.get("trusted") or reviewer_id is None:
        return blocked_uncertainty(
            payload,
            ["trusted_scientific_approval", "model.approved_uncertainty_model"],
            "Monte Carlo is blocked because Boolean approval flags are not trusted scientific evidence.",
        )
    if not scenario_snapshot:
        return blocked_uncertainty(payload, ["scenario_id"], "Monte Carlo requires a project-owned process scenario.")
    if payload.get("process_model") != "co2_capture" or payload.get("output_model") != "captured_co2_mass_flow_kg_s":
        return blocked_uncertainty(payload, ["process_model/output_model"], "Monte Carlo currently supports only CO2 capture output from the co2_capture process model.")
    distributions = payload["distributions"]
    missing.extend(key for key in base if key not in distributions)
    supported = {"co2_capture_fraction", "gas_flow_rate"}
    unsupported_distributions = sorted(set(distributions) - supported)
    missing.extend([f"{key}.unsupported_process_variable" for key in unsupported_distributions])
    if missing:
        return blocked_uncertainty(payload, sorted(set(missing)), "Monte Carlo requires an explicit source-backed or assumption-labeled distribution for each parameter.")
    seed = payload.get("random_seed", 42)
    rng = random.Random(seed)
    samples = payload["samples"]
    parameter_samples: dict[str, list[float]] = {}
    for key, distribution in distributions.items():
        low = _number(distribution.get("low"))
        high = _number(distribution.get("high"))
        if low is None or high is None or low > high:
            missing.append(key)
            continue
        source = distribution.get("source")
        if not source:
            missing.append(f"{key}.source")
        classification = distribution.get("classification")
        if classification not in {"measurement", "literature_variability", "model_error", "engineering_assumption"}:
            missing.append(f"{key}.classification")
        parameter_samples[key] = [rng.uniform(low, high) for _ in range(samples)]
    if missing:
        return blocked_uncertainty(payload, sorted(set(missing)), "Monte Carlo distributions require finite low/high bounds, a source, and an uncertainty classification.")
    output: list[float] = []
    successful_inputs: dict[str, list[float]] = {key: [] for key in parameter_samples}
    failed_count = 0
    rejected_count = 0
    successful_evaluations = 0
    for i in range(samples):
        candidate = deepcopy(scenario_snapshot)
        failed = False
        for key, values in parameter_samples.items():
            value = values[i]
            if key == "co2_capture_fraction":
                if value < 0 or value > 1:
                    rejected_count += 1
                    failed = True
                    break
                candidate.setdefault("operating_overrides", {})["co2_capture_fraction"] = {
                    "value": str(value),
                    "unit": "fraction",
                }
            elif key == "gas_flow_rate":
                if value <= 0:
                    rejected_count += 1
                    failed = True
                    break
                candidate.setdefault("gas_stream", {}).setdefault("conditions", {})["gas_flow_rate"] = {
                    "value": str(value),
                    "unit": "kg/s",
                }
        if failed:
            continue
        result = calculate_engineering("co2_capture", candidate)
        if result["status"] != "ready":
            failed_count += 1
            continue
        captured = _number(result["results"]["captured_co2_mass_flow_kg_s"])
        if captured is None or not math.isfinite(captured):
            failed_count += 1
            continue
        output.append(captured)
        for key, values in parameter_samples.items():
            successful_inputs[key].append(values[i])
        successful_evaluations += 1
    if successful_evaluations == 0:
        return {
            "status": "blocked",
            "input_hash": input_hash(payload),
            "method": {"type": "monte_carlo_uniform_explicit_bounds", "seed": seed, "version": "mp8-uncertainty-1.0"},
            "results": {
                "samples": samples,
                "successful_evaluations": successful_evaluations,
                "failed_evaluations": failed_count,
                "rejected_samples": rejected_count,
            },
            "missing_inputs": ["process_output.no_successful_evaluations"],
            "warnings": ["No Monte Carlo sample produced a finite valid process result."],
        }
    ordered = sorted(output)
    checkpoint_count = min(10, successful_evaluations)
    convergence = []
    for checkpoint in range(1, checkpoint_count + 1):
        count = max(1, successful_evaluations * checkpoint // checkpoint_count)
        subset = ordered[:count]
        convergence.append({
            "sample_count": count,
            "mean": sum(subset) / count,
            "p05": subset[int(0.05 * (count - 1))],
            "p95": subset[int(0.95 * (count - 1))],
        })
    sensitivity_ranking = []
    output_mean = sum(output) / successful_evaluations
    for key, values in successful_inputs.items():
        input_mean = sum(values) / successful_evaluations
        covariance = sum(
            (values[i] - input_mean) * (output[i] - output_mean)
            for i in range(successful_evaluations)
        ) / max(1, successful_evaluations - 1)
        sensitivity_ranking.append({"parameter": key, "covariance_proxy": covariance})
    sensitivity_ranking.sort(key=lambda row: abs(row["covariance_proxy"]), reverse=True)
    return {
        "status": "ready",
        "input_hash": input_hash(payload),
        "method": {"type": "monte_carlo_uniform_explicit_bounds", "seed": seed, "version": "mp8-uncertainty-1.0"},
        "results": {
            "samples": samples,
            "successful_evaluations": successful_evaluations,
            "failed_evaluations": failed_count,
            "rejected_samples": rejected_count,
            "p05": ordered[int(0.05 * (successful_evaluations - 1))],
            "p50": ordered[int(0.50 * (successful_evaluations - 1))],
            "p95": ordered[int(0.95 * (successful_evaluations - 1))],
            "parameter_samples": {key: values[:20] for key, values in parameter_samples.items()},
            "convergence": convergence,
            "parameter_sensitivity_ranking": sensitivity_ranking,
        },
        "missing_inputs": [],
        "warnings": ["Uniform bounds are used only for explicitly declared low/high ranges; this is not experimental validation."],
    }


def blocked_uncertainty(payload: dict[str, Any], missing: list[str], warning: str) -> dict[str, Any]:
    return {
        "status": "blocked",
        "input_hash": input_hash(payload),
        "method": {"version": "mp8-uncertainty-1.0"},
        "results": {},
        "missing_inputs": sorted(set(missing)),
        "warnings": [warning],
    }
